#include "FiberLine.h"

#include "Async/ParallelFor.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "DynamicMeshBuilder.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "MaterialDomain.h"
#include "Materials/Material.h"
#include "Materials/MaterialRenderProxy.h"
#include "PowerCanvas.h"
#include "PrimitiveSceneProxy.h"
#include "PrimitiveUniformShaderParametersBuilder.h"
#include "PrimitiveViewRelevance.h"
#include "SceneInterface.h"
#include "SceneView.h"
#include "StaticMeshResources.h"
#include <atomic>

// ---------------------------------------------------------------------------
// The mesh: fixed buffers, refilled

/** One frame of vertices, on its way from the game to the renderer. */
struct FFiberFrame
{
	static constexpr int32 MaxVertices = 120000, MaxSolid = 480000, MaxGlow = 36000;
	TArray<FVector3f> At;
	TArray<FPackedNormal> Basis; // along the strand, and outwards
	TArray<FVector2f> Uv;        // two sets
	TArray<FColor> Tint;
	TArray<uint32> Solid, Glow;
	int32 Vertices = 0, SolidIndices = 0, GlowIndices = 0;
	std::atomic<bool> bBusy{ false };

	FFiberFrame()
	{
		At.SetNumZeroed(MaxVertices);
		Basis.SetNumZeroed(MaxVertices * 2);
		Uv.SetNumZeroed(MaxVertices * 2);
		Tint.SetNumZeroed(MaxVertices);
		Solid.SetNumZeroed(MaxSolid);
		Glow.SetNumZeroed(MaxGlow);
	}
};

namespace Fiber
{
	class FIndices : public FIndexBuffer
	{
	public:
		virtual void InitRHI(FRHICommandListBase& RHICmdList) override
		{
			IndexBufferRHI = RHICmdList.CreateBuffer(FRHIBufferCreateDesc::CreateIndex<uint32>(TEXT("FiberIndices"), FFiberFrame::MaxSolid + FFiberFrame::MaxGlow)
				.AddUsage(EBufferUsageFlags::Dynamic | EBufferUsageFlags::ShaderResource).DetermineInitialState());
		}
	};

	class FProxy final : public FPrimitiveSceneProxy
	{
	public:
		virtual SIZE_T GetTypeHash() const override
		{
			static size_t UniquePointer;
			return reinterpret_cast<size_t>(&UniquePointer);
		}

		FProxy(UFiberMesh* Component)
			: FPrimitiveSceneProxy(Component)
			, Factory(GetScene().GetFeatureLevel(), "FFiberProxy")
			, Relevance(Component->GetMaterialRelevance(GetScene().GetFeatureLevel()))
		{
			for (int32 i = 0; i < 2; ++i)
			{
				Looks[i] = Component->GetMaterial(i) ? Component->GetMaterial(i) : UMaterial::GetDefaultMaterial(MD_Surface);
			}
			Buffers.StaticMeshVertexBuffer.SetUseFullPrecisionUVs(true); // a line is metres long and its pattern millimetres
			Buffers.InitWithDummyData(&Factory, FFiberFrame::MaxVertices, 2);
			BeginInitResource(&Indices);
		}

		virtual ~FProxy()
		{
			Buffers.PositionVertexBuffer.ReleaseResource();
			Buffers.StaticMeshVertexBuffer.ReleaseResource();
			Buffers.ColorVertexBuffer.ReleaseResource();
			Indices.ReleaseResource();
			Factory.ReleaseResource();
		}

		void Fill(FRHICommandListBase& RHICmdList, const FFiberFrame& F)
		{
			SolidCount = F.SolidIndices;
			GlowCount = F.GlowIndices;
			VertexCount = F.Vertices;
			if (VertexCount == 0) { return; }
			const auto Copy = [&RHICmdList](FRHIBuffer* To, const void* From, uint32 Bytes)
			{
				FMemory::Memcpy(RHICmdList.LockBuffer(To, 0, Bytes, RLM_WriteOnly), From, Bytes);
				RHICmdList.UnlockBuffer(To);
			};
			Copy(Buffers.PositionVertexBuffer.VertexBufferRHI, F.At.GetData(), VertexCount * sizeof(FVector3f));
			Copy(Buffers.StaticMeshVertexBuffer.TangentsVertexBuffer.VertexBufferRHI, F.Basis.GetData(), VertexCount * 2 * sizeof(FPackedNormal));
			Copy(Buffers.StaticMeshVertexBuffer.TexCoordVertexBuffer.VertexBufferRHI, F.Uv.GetData(), VertexCount * 2 * sizeof(FVector2f));
			Copy(Buffers.ColorVertexBuffer.VertexBufferRHI, F.Tint.GetData(), VertexCount * sizeof(FColor));
			uint32* Out = static_cast<uint32*>(RHICmdList.LockBuffer(Indices.IndexBufferRHI, 0, (SolidCount + GlowCount) * sizeof(uint32), RLM_WriteOnly));
			FMemory::Memcpy(Out, F.Solid.GetData(), SolidCount * sizeof(uint32));
			FMemory::Memcpy(Out + SolidCount, F.Glow.GetData(), GlowCount * sizeof(uint32));
			RHICmdList.UnlockBuffer(Indices.IndexBufferRHI);
		}

		virtual void GetDynamicMeshElements(const TArray<const FSceneView*>& Views, const FSceneViewFamily& Family, uint32 VisibilityMap, FMeshElementCollector& Collector) const override
		{
			for (int32 ViewIndex = 0; ViewIndex < Views.Num(); ++ViewIndex)
			{
				if (!(VisibilityMap & (1 << ViewIndex))) { continue; }
				for (int32 i = 0; i < 2; ++i)
				{
					const int32 Count = i ? GlowCount : SolidCount;
					if (Count == 0) { continue; }
					FMeshBatch& Batch = Collector.AllocateMesh();
					FMeshBatchElement& Element = Batch.Elements[0];
					Element.IndexBuffer = &Indices;
					Batch.VertexFactory = &Factory;
					Batch.MaterialRenderProxy = Looks[i]->GetRenderProxy();
					FDynamicPrimitiveUniformBuffer& Uniforms = Collector.AllocateOneFrameResource<FDynamicPrimitiveUniformBuffer>();
					FPrimitiveUniformShaderParametersBuilder Builder;
					BuildUniformShaderParameters(Builder);
					Uniforms.Set(Collector.GetRHICommandList(), Builder);
					Element.PrimitiveUniformBufferResource = &Uniforms.UniformBuffer;
					Element.FirstIndex = i ? SolidCount : 0;
					Element.NumPrimitives = Count / 3;
					Element.MinVertexIndex = 0;
					Element.MaxVertexIndex = VertexCount - 1;
					Batch.ReverseCulling = IsLocalToWorldDeterminantNegative();
					Batch.Type = PT_TriangleList;
					Batch.DepthPriorityGroup = SDPG_World;
					Batch.bCanApplyViewModeOverrides = false;
					Collector.AddMesh(ViewIndex, Batch);
				}
			}
		}

		virtual FPrimitiveViewRelevance GetViewRelevance(const FSceneView* View) const override
		{
			FPrimitiveViewRelevance Result;
			Result.bDrawRelevance = IsShown(View);
			Result.bShadowRelevance = IsShadowCast(View);
			Result.bDynamicRelevance = true;
			Result.bRenderInMainPass = ShouldRenderInMainPass();
			Result.bUsesLightingChannels = GetLightingChannelMask() != GetDefaultLightingChannelMask();
			Result.bRenderCustomDepth = ShouldRenderCustomDepth();
			Relevance.SetPrimitiveViewRelevance(Result);
			Result.bVelocityRelevance = DrawsVelocity() && Result.bOpaque && Result.bRenderInMainPass;
			return Result;
		}

		virtual bool CanBeOccluded() const override { return !Relevance.bDisableDepthTest; }
		virtual uint32 GetMemoryFootprint() const override { return sizeof(*this) + FPrimitiveSceneProxy::GetAllocatedSize(); }

	private:
		UMaterialInterface* Looks[2];
		FStaticMeshVertexBuffers Buffers;
		FIndices Indices;
		FLocalVertexFactory Factory;
		FMaterialRelevance Relevance;
		int32 SolidCount = 0, GlowCount = 0, VertexCount = 0;
	};
}

UFiberMesh::UFiberMesh()
{
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	SetCanEverAffectNavigation(false);
	bCastDynamicShadow = true;
	CastShadow = true;
	bVisibleInRayTracing = false;
	bAffectDynamicIndirectLighting = false;
	bAffectDistanceFieldLighting = false;
}

FPrimitiveSceneProxy* UFiberMesh::CreateSceneProxy()
{
	return new Fiber::FProxy(this);
}

FBoxSphereBounds UFiberMesh::CalcBounds(const FTransform& LocalToWorld) const
{
	return FBoxSphereBounds(Extent).TransformBy(LocalToWorld);
}

FFiberFrame* UFiberMesh::Open()
{
	for (TSharedPtr<FFiberFrame, ESPMode::ThreadSafe>& Frame : Frames)
	{
		if (!Frame.IsValid()) { Frame = MakeShared<FFiberFrame, ESPMode::ThreadSafe>(); }
		if (!Frame->bBusy.load(std::memory_order_acquire)) { return Frame.Get(); }
	}
	return nullptr;
}

bool UFiberMesh::Submit(FFiberFrame* Frame, const FBox& Box)
{
	if (!SceneProxy) { return false; }
	Extent = Box;
	UpdateBounds();
	MarkRenderTransformDirty();
	for (TSharedPtr<FFiberFrame, ESPMode::ThreadSafe>& Kept : Frames)
	{
		if (Kept.Get() != Frame) { continue; }
		Kept->bBusy.store(true, std::memory_order_release);
		Fiber::FProxy* Proxy = static_cast<Fiber::FProxy*>(SceneProxy);
		ENQUEUE_RENDER_COMMAND(FiberFill)([Proxy, Data = Kept](FRHICommandListImmediate& RHICmdList)
		{
			Proxy->Fill(RHICmdList, *Data);
			Data->bBusy.store(false, std::memory_order_release);
		});
	}
	return true;
}

// ---------------------------------------------------------------------------
// Ends

FFiberEnd FFiberEnd::World(const FVector& Point)
{
	FFiberEnd End;
	End.At = Point;
	return End;
}

FFiberEnd FFiberEnd::On(const USceneComponent* InPart, FName InBone, const FVector& Point)
{
	FFiberEnd End;
	End.Part = InPart;
	End.Bone = InBone;
	End.bHeld = InPart != nullptr;
	End.At = End.bHeld ? End.Frame().InverseTransformPosition(Point) : Point;
	return End;
}

FFiberEnd FFiberEnd::OnLine(int32 Id, float InAlong)
{
	FFiberEnd End;
	End.Line = Id;
	End.Along = InAlong;
	return End;
}

bool FFiberEnd::IsLost() const
{
	return bHeld && (!Part.IsValid() || (Part->GetOwner() && Part->GetOwner()->IsActorBeingDestroyed()) || (Bone != NAME_None && !Part->IsVisible()));
}

FTransform FFiberEnd::Frame() const
{
	const USceneComponent* Holder = Part.Get();
	return !Holder ? FTransform::Identity : Bone != NAME_None && Holder->DoesSocketExist(Bone) ? Holder->GetSocketTransform(Bone) : Holder->GetComponentTransform();
}

// ---------------------------------------------------------------------------
// Drawing

/** A line worked out for drawing: its centre, a frame that rolls as little as it can, and its size at every node. */
struct FFiberSpine
{
	static constexpr int32 Max = 84;
	int32 N = 0;
	FVector3f C[Max], T[Max], X[Max], Y[Max];
	float S[Max], Big[Max], Clear[Max], Phase[Max], Dot[Max]; // Dot: centimetres to a pixel there

	void Sample(float Along, FVector3f& At, FVector3f& Way, float& Size) const
	{
		int32 I = 0;
		while (I < N - 2 && S[I + 1] < Along) { ++I; }
		const float K = FMath::Clamp((Along - S[I]) / FMath::Max(S[I + 1] - S[I], 0.01f), 0.f, 1.f);
		At = FMath::Lerp(C[I], C[I + 1], K);
		Way = FMath::Lerp(T[I], T[I + 1], K).GetSafeNormal();
		Size = FMath::Lerp(Big[I], Big[I + 1], K);
	}
};

/** Writes into its own stretch of a frame, so that lines can be drawn side by side on several threads. */
struct FFiberPen
{
	FFiberFrame* F = nullptr;
	int32 V = 0, S = 0, G = 0;          // next vertex, solid index and glow index
	int32 VEnd = 0, SEnd = 0, GEnd = 0; // where this stretch stops
	FVector3f Eye, Right, Up;
	FVector Origin;
	float Focal = 800.f; // pixels per unit of slope

	FORCEINLINE int32 Vertex(const FVector3f& At, const FVector3f& Out, const FVector3f& Along, float U, float Around, float Kind, float Way, FColor Tint)
	{
		F->At[V] = At;
		F->Basis[V * 2] = FPackedNormal(FVector4f(Along, 0.f));
		F->Basis[V * 2 + 1] = FPackedNormal(FVector4f(Out, 1.f));
		F->Uv[V * 2] = FVector2f(U, Around);
		F->Uv[V * 2 + 1] = FVector2f(Kind, Way);
		F->Tint[V] = Tint;
		return V++;
	}
	FORCEINLINE void Tri(int32 A, int32 B, int32 C)
	{
		uint32* Out = &F->Solid[S];
		Out[0] = A; Out[1] = B; Out[2] = C;
		S += 3;
	}
	FORCEINLINE void GlowTri(int32 A, int32 B, int32 C)
	{
		uint32* Out = &F->Glow[G];
		Out[0] = A; Out[1] = B; Out[2] = C;
		G += 3;
	}
	bool Fits(int32 Vertices, int32 Solids, int32 Glows = 0) const { return V + Vertices <= VEnd && S + Solids <= SEnd && G + Glows <= GEnd; }
	/** Whatever hangs in front of the lens gives way to the view. */
	float Lens(const FVector3f& At) const { return PowerArt::Ease((FVector3f::Dist(At, Eye) - 70.f) / 260.f); }
	/** How much wider something must be drawn to cover at least Pixels. */
	float Widen(const FVector3f& At, float Width, float Pixels) const { return FMath::Max(1.f, Pixels * FVector3f::Dist(At, Eye) / (Focal * Width)); }

	/** A tube of flat sides along Count points. Shape gives centre, outward frame, radius and colour of each ring. */
	template<class TShape> void Tube(int32 Count, int32 Sides, float Kind, TShape Shape)
	{
		static const FVector2f Rim[2][5] = {
			{ FVector2f(1.f, 0.f), FVector2f(-0.5f, 0.8660254f), FVector2f(-0.5f, -0.8660254f), FVector2f(1.f, 0.f), FVector2f(0.f, 0.f) },
			{ FVector2f(1.f, 0.f), FVector2f(0.f, 1.f), FVector2f(-1.f, 0.f), FVector2f(0.f, -1.f), FVector2f(1.f, 0.f) } };
		const FVector2f* Ring = Rim[Sides - 3];
		if (!Fits(Count * (Sides + 1), (Count - 1) * Sides * 6)) { return; }
		const int32 First = V, Row = Sides + 1;
		for (int32 I = 0; I < Count; ++I)
		{
			FVector3f C, T, X, Y;
			float R, U;
			FVector2f Bare; // which way it looks out of the bundle: the sides turned inwards are in shade
			FColor Tint;
			Shape(I, C, T, X, Y, R, U, Bare, Tint);
			for (int32 J = 0; J <= Sides; ++J)
			{
				const FVector3f Out = X * Ring[J].X + Y * Ring[J].Y;
				Vertex(C + Out * R, Out, T, U, float(J) / Sides, Kind, 1.f - 0.5f * FMath::Max(0.f, Bare.Size() - (Ring[J] | Bare)), Tint);
			}
		}
		for (int32 I = 0; I + 1 < Count; ++I)
		{
			for (int32 J = 0; J < Sides; ++J)
			{
				const int32 A = First + I * Row + J;
				Tri(A, A + Row, A + 1);
				Tri(A + 1, A + Row, A + Row + 1);
			}
		}
	}

	/** A loose hair: a ribbon that faces the eye. */
	template<class TPath> void Hair(int32 Count, float Width, float Kind, FColor Tint, float Fade, TPath Path)
	{
		if (!Fits(Count * 2, (Count - 1) * 6)) { return; }
		const int32 First = V;
		FVector3f Last = Path(0.f), Here = Last;
		for (int32 I = 0; I < Count; ++I)
		{
			const float U = float(I) / (Count - 1);
			const FVector3f Next = Path(FMath::Min(1.f, U + 1.f / (Count - 1)));
			const FVector3f T = (Next - Last).GetSafeNormal(SMALL_NUMBER, FVector3f::UpVector), View = (Eye - Here).GetSafeNormal();
			const FVector3f D = (T ^ View).GetSafeNormal(SMALL_NUMBER, Right);
			const float W = 0.5f * Width * Widen(Here, Width, 1.15f) * (1.f - 0.65f * U);
			FColor Ink = Tint;
			Ink.A = uint8(Ink.A * Lens(Here) * (1.f - Fade * U));
			const FVector3f Out = (View + Up * 0.55f).GetSafeNormal();
			Vertex(Here - D * W, Out, T, U, 0.f, Kind + 2.f, 1.f, Ink);
			Vertex(Here + D * W, Out, T, U, 1.f, Kind + 2.f, 1.f, Ink);
			if (I)
			{
				const int32 A = First + I * 2 - 2;
				Tri(A, A + 2, A + 1);
				Tri(A + 1, A + 2, A + 3);
			}
			Last = Here;
			Here = Next;
		}
	}

	/** A round light facing the eye. */
	void Flare(const FVector3f& At, float Radius, FColor Tint)
	{
		if (!Fits(4, 0, 6) || Tint.A < 2) { return; }
		const int32 A = V;
		for (int32 I = 0; I < 4; ++I)
		{
			const FVector2f K(I == 1 || I == 2 ? 1.f : 0.f, I >= 2 ? 1.f : 0.f);
			Vertex(At + Right * (Radius * (K.X * 2.f - 1.f)) + Up * (Radius * (K.Y * 2.f - 1.f)), -Right, Up, K.X, K.Y, 1.f, 0.f, Tint);
		}
		GlowTri(A, A + 1, A + 2);
		GlowTri(A, A + 2, A + 3);
	}
};

namespace Fiber
{
	using namespace PowerArt;

	constexpr int32 PoolLines = 128, PoolFringes = 110, PoolThreads = 420;
	constexpr int32 FineNodes = 60, CoarseNodes = 30, CoilNodes = 42;
	constexpr float Strand = 1.72f; // radius of one of the three strands of a full bundle
	constexpr float Bundle = 2.35f * Strand;
	constexpr int32 Rays = 9, RayNodes = 7;

	/** How far along node I sits: finely spaced near the hand, where the camera is. */
	float Spread(int32 I, int32 N, bool bFine)
	{
		const float U = float(I) / (N - 1);
		return FMath::Lerp(U, U * U, bFine ? 0.55f : 0.4f);
	}

	/** A line of few nodes is drawn with as many again between them, or it would show its corners. A coil pulled tight has none. */
	int32 Drawn(int32 Nodes, bool bCoil, bool bLoose) { return (bLoose || !bCoil) && Nodes * 2 - 1 <= FFiberSpine::Max ? Nodes * 2 - 1 : Nodes; }

	/** A line that has been let go comes apart into fewer, longer ones. */
	int32 HairCount(bool bFine, bool bCoil, bool bLoose) { return bCoil ? (bLoose ? 2 : 3) : bFine ? (bLoose ? 7 : 13) : bLoose ? 2 : 3; }
	int32 HairNodes(bool bLoose) { return bLoose ? 15 : 7; } // a long loose one shows its corners sooner

	struct FBudget { int32 V, S, G; };
	FBudget Cost(int32 Nodes, bool bFine, bool bCoil, bool bLoose)
	{
		// Must cover everything Weave draws.
		const int32 Hairs = HairCount(bFine, bCoil, bLoose);
		FBudget B;
		if (bCoil) { B = { Nodes * (bFine ? 5 : 3) * 4, (Nodes - 1) * (bFine ? 5 : 3) * 18, 0 }; }
		else if (bFine) { B = { Nodes * (3 * 5 + 2 * 4), (Nodes - 1) * (3 * 24 + 2 * 18), 0 }; }
		else { B = { Nodes * 3 * 4, (Nodes - 1) * 3 * 18, 0 }; }
		B.V += Hairs * HairNodes(bLoose) * 2 + Nodes * 2 + 8;
		B.S += Hairs * (HairNodes(bLoose) - 1) * 6;
		B.G += (Nodes - 1) * 6 + 12;
		return B;
	}
	FBudget RootCost(bool bFine)
	{
		const int32 N = bFine ? Rays + 2 : Rays - 2;
		return { N * (RayNodes * 4 + 5 * 2) + 4, N * ((RayNodes - 1) * 18 + 4 * 6), 6 };
	}
	constexpr int32 ThreadNodes = 6;
}

bool AFiberLoom::Trace(const FStrand& L, FFiberSpine& Sp, const FFiberPen& Pen) const
{
	using namespace Fiber;
	const bool bLoose = L.Loose >= 0.f, bBand = L.bCoil && !bLoose;
	const int32 N = Sp.N = Drawn(L.Nodes, L.bCoil, bLoose);
	const int32 Every = N == L.Nodes ? 1 : 2;
	for (int32 I = 0; I < L.Nodes; ++I) { Sp.C[I * Every] = FVector3f(L.P[I] - Pen.Origin); }
	if (bLoose)
	{
		// Fibre has no corners: whatever kinks the fall leaves are drawn as bends.
		for (int32 Pass = 0; Pass < 4; ++Pass)
		{
			FVector3f Last = Sp.C[0];
			for (int32 I = Every; I + Every < N; I += Every)
			{
				const FVector3f Mean = Sp.C[I] * 0.4f + (Last + Sp.C[I + Every]) * 0.3f;
				Last = Sp.C[I];
				Sp.C[I] = Mean;
			}
		}
	}
	if (Every == 2)
	{
		for (int32 I = 1; I < N; I += 2)
		{
			const FVector3f A = Sp.C[I - 1], B = Sp.C[I + 1];
			Sp.C[I] = (A + B) * 0.5625f - (Sp.C[FMath::Max(I - 3, 0)] + Sp.C[FMath::Min(I + 3, N - 1)]) * 0.0625f;
		}
	}
	Sp.S[0] = 0.f;
	for (int32 I = 1; I < N; ++I) { Sp.S[I] = Sp.S[I - 1] + FVector3f::Dist(Sp.C[I], Sp.C[I - 1]); }
	if (Sp.S[N - 1] < 2.f) { return false; }
	FVector3f Way = (Sp.C[N - 1] - Sp.C[0]).GetSafeNormal(SMALL_NUMBER, FVector3f::ForwardVector);
	FVector3f Side = (Way ^ FVector3f(0.13f, 0.21f, 0.97f)).GetSafeNormal(SMALL_NUMBER, FVector3f::RightVector);
	const float Pitch = L.bCoil ? 26.f : 78.f, Width = 2.f * Bundle * L.Thick;
	// Once it has snapped it is thread again, and may be as fine as one.
	const float Pixels = (L.bCoil ? 5.f : L.bFine ? 5.f : 3.f) * (bLoose ? 1.f - 0.5f * Ease(L.Loose / 0.09f) : 1.f);
	const FVector3f Core(L.Core - Pen.Origin), Axis(L.Axis);
	float Turn = Rnd(L.Seed) * 6.f;
	for (int32 I = 0; I < N; ++I)
	{
		const FVector3f Step = Sp.C[FMath::Min(I + 1, N - 1)] - Sp.C[FMath::Max(I - 1, 0)];
		Way = Step.GetSafeNormal(SMALL_NUMBER, Way);
		Side = (Side - Way * (Side | Way)).GetSafeNormal(SMALL_NUMBER, (Way ^ FVector3f::UpVector).GetSafeNormal(SMALL_NUMBER, FVector3f::RightVector));
		if (bBand)
		{
			// A band lies flat: X looks out of the body, Y runs up it.
			const FVector3f Off = Sp.C[I] - Core, Out = Off - Axis * (Off | Axis);
			Side = (Out - Way * (Out | Way)).GetSafeNormal(SMALL_NUMBER, Side);
		}
		Sp.T[I] = Way;
		Sp.X[I] = Side;
		Sp.Y[I] = Way ^ Side;
		// Close to the lens it draws in to a thread instead of barring the picture.
		const float Near = Pen.Lens(Sp.C[I]);
		Sp.Dot[I] = FVector3f::Dist(Sp.C[I], Pen.Eye) / Pen.Focal;
		Sp.Big[I] = L.Thick * FMath::Min(Pen.Widen(Sp.C[I], Width, Pixels), 4.5f) * (0.16f + 0.84f * Near);
		// The twist is laid tighter where it can be seen; far off it would only flicker.
		if (I) { Turn += FMath::Min((Sp.S[I] - Sp.S[I - 1]) * 2.f * PI / (Pitch * FMath::Max(Sp.Big[I], 0.4f)), L.bCoil ? 0.8f : 0.6f); }
		Sp.Phase[I] = Turn;
		Sp.Clear[I] = Ease(Near / 0.12f);
	}
	return true;
}

void AFiberLoom::Weave(const FStrand& L, FFiberPen& Pen) const
{
	using namespace Fiber;
	FFiberSpine Sp;
	if (!Trace(L, Sp, Pen)) { return; }
	const int32 N = Sp.N;
	const float Long = Sp.S[N - 1], Gone = L.Loose < 0.f ? 0.f : Clamp01(L.Loose / L.Life);
	const bool bReeled = L.IsReeled();
	// Loose line opens up: the strands part and wander, then break into pieces.
	const float Flying = L.bCoil ? 0.f : 1.f - Ease((L.Age - L.Flight) / 0.09f);
	const float Open = FMath::Max3(0.55f * Flying, Clamp01(L.Slack / 160.f) * 0.45f, L.Loose < 0.f ? 0.f : bReeled ? 0.25f : 0.3f + (L.bCoil ? 0.8f : 1.5f) * Ease(Gone * 1.4f));
	const float Dissolve = L.Loose < 0.f ? 0.f : Ease((Gone - (bReeled ? 0.6f : 0.2f)) / (bReeled ? 0.4f : 0.75f));
	const float Load = L.Load, Seed = Rnd(L.Seed);
	const uint8 Lit = uint8(255.f * Clamp01(Load / 1.5f)), Eaten = uint8(255.f * Dissolve);
	const auto Ink = [&](int32 I, float Tone, float Strength = 1.f)
	{
		return FColor(Lit, Eaten, uint8(255.f * Tone), uint8(255.f * Sp.Clear[I] * Strength));
	};
	// The line comes out of the wrist thin and swells to its full size; a torn end tapers to nothing.
	const auto Swell = [&](int32 I)
	{
		float K = L.bCoil ? FMath::Min(1.f, 0.35f + (Long - Sp.S[I]) / 14.f) : 0.5f + 0.5f * Clamp01(Sp.S[I] / 16.f);
		if (L.Loose >= 0.f)
		{
			// Torn ends run out in threads; the rest loses its body at once, as the strands part.
			if (!L.bKeepNear) { K *= 0.25f + 0.75f * Clamp01(Sp.S[I] / 140.f); }
			if (!L.bKeepFar) { K *= 0.25f + 0.75f * Clamp01((Long - Sp.S[I]) / 140.f); }
			K *= (1.f - 0.45f * Ease(L.Loose / 0.09f)) * (1.f - 0.5f * Ease(Gone * 1.2f));
		}
		return K * Sp.Big[I];
	};

	const int32 Bodies = 3;
	const bool bBand = L.bCoil && L.Loose < 0.f;
	const int32 Sides = L.bFine && !L.bCoil ? 4 : 3;
	static const float Tones[3] = { 0.f, 0.5f, 1.f }; // silver, clear, graphite
	const float Dark = L.Loose < 0.f ? 1.f : 1.f - 0.65f * Ease(L.Loose / 0.06f); // loose threads are lit from all round: none stays black
	for (int32 K = 0; K < Bodies; ++K)
	{
		Pen.Tube(N, Sides, Seed + K * 0.31f - FMath::FloorToFloat(Seed + K * 0.31f), [&](int32 I, FVector3f& C, FVector3f& T, FVector3f& X, FVector3f& Y, float& R, float& U, FVector2f& Bare, FColor& Tint)
		{
			const float Size = Swell(I), A = Sp.Phase[I] + K * 2.f * PI / Bodies;
			float Sn, Cs;
			FMath::SinCos(&Sn, &Cs, A);
			// Three strands laid round each other. In a band they lie side by side, the clear one in the middle.
			FVector2f Off = bBand ? FVector2f(0.35f + 0.3f * Sn, (K - 1) * 1.8f) : FVector2f(Cs, Sn) * 1.12f;
			Off *= Strand * (1.f + 1.6f * Open) * Size;
			if (Open > 0.01f)
			{
				// As it thins, the strands wander apart by as much as before.
				const float W = Sp.S[I] * 0.021f + K * 2.1f + L.Seed;
				Off += FVector2f(FMath::Sin(W * 1.7f + L.Age * 5.f), FMath::Cos(W * 1.3f - L.Age * 4.f)) * (5.5f * Open * Clamp01(Sp.S[I] / 60.f) * (L.Loose < 0.f ? Size : FMath::Max(Size, 1.4f * L.Thick)));
			}
			C = Sp.C[I] + Sp.X[I] * Off.X + Sp.Y[I] * Off.Y;
			T = Sp.T[I]; X = Sp.X[I]; Y = Sp.Y[I];
			// Never finer than the picture can hold: it goes by dissolving, not by breaking up into dots.
			R = FMath::Max(Strand * Size, (L.Loose < 0.f ? 0.5f : 0.62f) * Sp.Dot[I]);
			U = Sp.S[I] * 0.01f;
			Bare = bBand ? FVector2f(0.f, 0.3f * (1 - K)) : Off / (Strand * 1.4f * FMath::Max(Size, 0.2f) * (1.f + 5.f * Open));
			if (L.Loose >= 0.f) { Bare *= 0.35f; }
			Tint = Ink(I, (L.bCoil ? (K == 1 ? 0.5f : 0.42f * K) : Tones[K]) * Dark);
		});
	}
	if (L.bFine)
	{
		// Two finer strands wound the other way round it: they catch the light first. Too fine for a distance, where they sink in.
		for (int32 K = 0; K < 2; ++K)
		{
			Pen.Tube(N, 3, K ? 0.9f : 0.15f, [&](int32 I, FVector3f& C, FVector3f& T, FVector3f& X, FVector3f& Y, float& R, float& U, FVector2f& Bare, FColor& Tint)
			{
				const float Size = Swell(I), A = Sp.Phase[I] * (bBand ? 0.37f : -0.8f) + K * 2.6f + 1.f, Seen = Clamp01((0.95f - Sp.Dot[I]) / 0.4f);
				const float Far = Strand * (2.15f + 0.25f * FMath::Sin(Sp.S[I] * 0.017f + K * 3.f) + 3.2f * Open) * (0.3f + 0.7f * Seen);
				// Round a line; laced to and fro across the face of a band.
				if (bBand) { C = Sp.C[I] + (Sp.X[I] * 1.65f + Sp.Y[I] * (2.5f * FMath::Sin(A * 1.6f))) * (Strand * Size); }
				else { C = Sp.C[I] + (Sp.X[I] * FMath::Sin(A) + Sp.Y[I] * FMath::Cos(A)) * (Far * Size); }
				T = Sp.T[I]; X = Sp.X[I]; Y = Sp.Y[I];
				R = Strand * 0.34f * Size * (0.2f + 0.8f * Seen);
				U = Sp.S[I] * 0.01f;
				Bare = FVector2f::ZeroVector;
				Tint = Ink(I, 0.25f);
			});
		}
	}

	// Stray hairs: they leave the bundle, bow out into the light and mostly come back.
	const bool bLoose = L.Loose >= 0.f;
	const int32 Hairs = bReeled ? 0 : HairCount(L.bFine, L.bCoil, bLoose);
	for (int32 K = 0; K < Hairs; ++K)
	{
		const int32 J = L.Seed * 7 + K * 5;
		const float Start = (L.bFine ? FMath::Pow(Rnd(J), 1.6f) : Rnd(J)) * Long * 0.95f;
		const float Run = bLoose ? FMath::Min(130.f + 170.f * Rnd(J + 1), Long * 0.6f) : FMath::Min((26.f + 62.f * Rnd(J + 1)) * (1.f + Open), Long * 0.5f);
		const float Bow = (bLoose ? (6.f + 16.f * Rnd(J + 2)) * (0.4f + Ease(Gone * 1.5f)) : (2.5f + 6.f * Rnd(J + 2)) * (1.f + Open)) * FMath::Min(L.Thick, 1.f) * (L.bCoil ? 0.8f : 1.f);
		const float Angle = Rnd(J + 3) * 6.28f;
		const bool bFree = (K & 1) != 0;
		FVector3f At, Way; float Size;
		Sp.Sample(Start, At, Way, Size);
		if (FVector3f::Dist(At, Pen.Eye) > (bLoose ? 1.5f : 0.75f) * Pen.Focal) { continue; } // from further off they are only noise
		const FVector3f Side = (Way ^ FVector3f(0.2f, 0.33f, 0.92f)).GetSafeNormal(SMALL_NUMBER, FVector3f::RightVector), Out = Way ^ Side;
		const float Stir = FMath::Sin(L.Age * (3.f + 3.f * Rnd(J + 4)) + K) * 0.3f;
		const FVector3f Lift = Side * FMath::Cos(Angle + Stir) + Out * FMath::Sin(Angle + Stir);
		Pen.Hair(HairNodes(bLoose), 0.34f + 0.22f * Rnd(J + 5), Rnd(J + 6), FColor(Lit / 2, Eaten, 60, 235), bFree ? 0.7f : 0.f, [&](float U)
		{
			FVector3f Q, D; float Z;
			Sp.Sample(FMath::Min(Start + Run * U, Long), Q, D, Z);
			const float Arch = bFree ? U * U * (1.f + 0.25f * FMath::Sin(U * 5.f + K)) : FMath::Sin(PI * U);
			return Q + Lift * (Bundle * 0.6f * Z + Bow * Arch) + Side * (Bow * 0.3f * FMath::Sin(U * 5.f + K * 2.f) * U);
		});
	}

	// Light in the fibre spills a little; a plucked line blurs into a spindle.
	const float Glow = Load * (1.f - Gone) * (L.bCoil ? 0.8f : 1.f);
	if (Glow > 0.02f && Pen.Fits(N * 2, 0, (N - 1) * 6))
	{
		const int32 First = Pen.V;
		for (int32 I = 0; I < N; ++I)
		{
			const FVector3f D = (Sp.T[I] ^ (Pen.Eye - Sp.C[I])).GetSafeNormal(SMALL_NUMBER, Pen.Right);
			const float U = Sp.S[I] / Long;
			const float W = Bundle * Swell(I) * 2.3f + FMath::Abs(L.Shake) * FMath::Sin(PI * U) * 0.8f;
			const FColor Tint = Ink(I, 0.f);
			Pen.Vertex(Sp.C[I] - D * W, -Pen.Right, Sp.T[I], Sp.S[I] * 0.01f, 0.f, 0.f, U, Tint);
			Pen.Vertex(Sp.C[I] + D * W, -Pen.Right, Sp.T[I], Sp.S[I] * 0.01f, 1.f, 0.f, U, Tint);
			if (I)
			{
				const int32 A = First + I * 2 - 2;
				Pen.GlowTri(A, A + 2, A + 1);
				Pen.GlowTri(A + 1, A + 2, A + 3);
			}
		}
	}
	if (!L.bCoil)
	{
		// A spark at the wrist as it fires, and where it bites.
		const float Fire = 1.f - Ease(L.Age / 0.11f), Bite = L.bStruck ? 1.f - Ease((L.Age - L.Flight) / 0.16f) : 0.f;
		if (L.bFine) { Pen.Flare(Sp.C[0], 34.f, FColor(255, 255, 255, uint8(210.f * Fire * Sp.Clear[0]))); }
		Pen.Flare(Sp.C[N - 1], (L.bFine ? 70.f : 34.f), FColor(255, 255, 255, uint8(235.f * Bite * Sp.Clear[N - 1])));
	}
}

void AFiberLoom::Fringe(const FRoot& R, FFiberPen& Pen) const
{
	using namespace Fiber;
	const FTransform Frame = R.At.Frame();
	const FVector Point = Place(R.At), Out = Frame.TransformVectorNoScale(R.Normal);
	const FVector Lean = Frame.TransformVectorNoScale(R.Pull);
	const FVector3f At(Point - Pen.Origin), N(Out), L(Lean);
	const FVector3f X = (N ^ FVector3f(0.17f, 0.31f, 0.93f)).GetSafeNormal(SMALL_NUMBER, FVector3f::ForwardVector), Y = N ^ X;
	const float Grown = Ease(R.Age / 0.11f), Gone = 1.f - Clamp01(R.Left / 0.55f);
	const float Clear = Pen.Lens(At);
	if (Clear < 0.02f) { return; }
	const float Stem = R.Size * 0.62f, Wide = Pen.Widen(At, 2.f, R.bFine ? 2.f : 1.6f);
	const int32 Count = R.bFine ? Rays + 2 : Rays - 2;
	const uint8 Eaten = uint8(255.f * Ease(Gone)), Lit = uint8(110.f * (1.f - Ease(R.Age / 0.5f)) + 28.f);
	// On a body the strands wrap round it; on a wall they lie flat.
	const auto Lie = [&](const FVector3f& Way, float Far, float High)
	{
		if (R.Curve <= 1.f) { return At + Way * Far + N * High; }
		const float A = FMath::Min(Far / R.Curve, 2.2f);
		return At + (Way * FMath::Sin(A) - N * (1.f - FMath::Cos(A))) * R.Curve + (N * FMath::Cos(A) + Way * FMath::Sin(A)) * High;
	};
	for (int32 K = 0; K < Count; ++K)
	{
		const int32 J = R.Seed * 11 + K * 3;
		const float Angle = (K + 0.7f * Rnd(J)) * 2.f * PI / Count;
		const FVector3f Way = X * FMath::Cos(Angle) + Y * FMath::Sin(Angle), Cross = N ^ Way;
		const float Far = R.Size * (0.5f + 0.75f * Rnd(J + 1)) * Grown, Bend = (Rnd(J + 2) - 0.5f) * 0.9f;
		const float Tone = K % 3 == 0 ? 0.5f : K % 5 == 1 ? 1.f : 0.05f;
		const auto Path = [&](float U)
		{
			// The bundle comes apart above the surface, each strand curving down to lie on it like a root.
			const float Down = 1.f - FMath::Pow(1.f - U, 2.4f);
			FVector3f P = Lie((Way + Cross * (Bend * U)).GetSafeNormal(), Far * Down * (0.35f + 0.65f * U), 0.7f + 1.1f * Rnd(J + 3));
			const float Rise = FMath::Pow(1.f - U, 3.2f) * Stem;
			return P + L * Rise;
		};
		FVector3f Last = Path(0.f);
		FVector3f Pts[RayNodes];
		for (int32 I = 0; I < RayNodes; ++I) { Pts[I] = Path(float(I) / (RayNodes - 1)); }
		Pen.Tube(RayNodes, 3, Rnd(J + 4), [&](int32 I, FVector3f& C, FVector3f& T, FVector3f& Xa, FVector3f& Ya, float& Rad, float& U, FVector2f& Bare, FColor& Tint)
		{
			const float F = float(I) / (RayNodes - 1);
			C = Pts[I];
			T = (Pts[FMath::Min(I + 1, RayNodes - 1)] - Pts[FMath::Max(I - 1, 0)]).GetSafeNormal(SMALL_NUMBER, Way);
			Xa = (Cross - T * (Cross | T)).GetSafeNormal(SMALL_NUMBER, Cross);
			Ya = T ^ Xa;
			Rad = FMath::Lerp(1.25f, 0.3f, FMath::Pow(F, 0.8f)) * R.Thick * Wide * (R.bFine ? 1.f : 0.85f);
			U = F * R.Size * 0.012f;
			Bare = FVector2f(0.f, 0.45f * (1.f - F));
			Tint = FColor(Lit, Eaten, uint8(255.f * Tone), uint8(255.f * Clear));
		});
		// Each splits again into hair.
		Pen.Hair(5, 0.5f, Rnd(J + 5), FColor(Lit, Eaten, 40, uint8(230.f * Clear)), 0.3f, [&](float U)
		{
			const float Turn = (K & 1 ? 0.75f : -0.75f) * U;
			return Lie((Way + Cross * (Bend * 0.6f + Turn)).GetSafeNormal(), Far * (0.45f + 0.75f * U), 0.8f);
		});
	}
}

// ---------------------------------------------------------------------------
// The loom

AFiberLoom::AFiberLoom()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // after the bodies have their pose and the camera its place
	Mesh = CreateDefaultSubobject<UFiberMesh>(TEXT("Fibre"));
	SetRootComponent(Mesh);
}

void AFiberLoom::Materials(TArray<UMaterialInterface*>& Into)
{
	Into.Add(LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/HeroVerse/Cinema/M_Fiber.M_Fiber")));
	Into.Add(LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/HeroVerse/Cinema/M_FiberGlow.M_FiberGlow")));
}

AFiberLoom* AFiberLoom::Get(AActor* Caster)
{
	UWorld* World = Caster ? Caster->GetWorld() : nullptr;
	if (!World || World->GetNetMode() == NM_DedicatedServer) { return nullptr; }
	TActorIterator<AFiberLoom> It(World);
	AFiberLoom* Loom = It ? *It : nullptr;
	if (!Loom)
	{
		Loom = World->SpawnActor<AFiberLoom>(Caster->GetActorLocation(), FRotator::ZeroRotator);
		if (!Loom) { return nullptr; }
		TArray<UMaterialInterface*> Looks;
		Materials(Looks);
		for (int32 i = 0; i < 2; ++i) { Loom->Mesh->SetMaterial(i, Looks[i]); }
		Loom->Strands.SetNum(Fiber::PoolLines);
		Loom->Fringes.SetNum(Fiber::PoolFringes);
		Loom->Threads.SetNum(Fiber::PoolThreads);
		Loom->Hulls.Reserve(16);
	}
	Loom->SetOwner(Caster);
	return Loom;
}

AFiberLoom::FStrand* AFiberLoom::Find(int32 Id)
{
	if (Id <= 0) { return nullptr; }
	FStrand& L = Strands[Id % Strands.Num()];
	return L.Id == Id ? &L : nullptr;
}

const AFiberLoom::FStrand* AFiberLoom::Find(int32 Id) const
{
	return const_cast<AFiberLoom*>(this)->Find(Id);
}

AFiberLoom::FStrand* AFiberLoom::Take()
{
	// An id is its slot plus a count, so an old number never answers for a new line.
	for (int32 Try = 0; Try < Strands.Num(); ++Try)
	{
		++Issued;
		const int32 Id = Issued;
		FStrand& L = Strands[Id % Strands.Num()];
		if (Id > 0 && L.Id == 0)
		{
			L = FStrand();
			L.Id = Id;
			L.Seed = (Id * 7) % 997;
			return &L;
		}
	}
	return nullptr;
}

FVector AFiberLoom::Place(const FFiberEnd& End) const
{
	if (End.Line)
	{
		const FStrand* L = Find(End.Line);
		if (!L) { return End.At; }
		const float X = FMath::Clamp(End.Along, 0.f, 1.f) * (L->Nodes - 1);
		const int32 I = FMath::Clamp(FMath::FloorToInt(X), 0, L->Nodes - 2);
		return FMath::Lerp(L->P[I], L->P[I + 1], double(X - I));
	}
	return End.bHeld ? End.Frame().TransformPosition(End.At) : End.At;
}

int32 AFiberLoom::Shoot(const FFiberShot& Shot)
{
	FStrand* L = Take();
	if (!L) { return 0; }
	L->From = Shot.From;
	L->To = Shot.To;
	L->A = Place(Shot.From);
	L->B = Place(Shot.To);
	L->Normal = Shot.To.Line ? Shot.Normal : Shot.To.Frame().InverseTransformVectorNoScale(Shot.Normal.GetSafeNormal());
	L->Age = -Shot.Delay;
	L->Flight = Shot.Flight > 0.f ? Shot.Flight : FMath::Clamp(float(FVector::Dist(L->A, L->B)) / 15000.f, 0.065f, 0.13f);
	L->Hold = Shot.Hold;
	L->Thick = Shot.Thick;
	L->Roots = Shot.Roots;
	L->Curve = Shot.Curve;
	L->Load = 0.6f;
	L->WantLoad = Shot.Load;
	L->bFine = Shot.bFine;
	L->Nodes = Shot.bFine ? Fiber::FineNodes : Fiber::CoarseNodes;
	for (int32 I = 0; I < L->Nodes; ++I) { L->P[I] = L->Q[I] = L->A; }
	return L->Id;
}

int32 AFiberLoom::Wrap(const FFiberWrap& Wrap)
{
	FStrand* L = Wrap.Body ? Take() : nullptr;
	if (!L) { return 0; }
	L->bCoil = true;
	L->Body = Wrap.Body;
	L->Low = Wrap.From;
	L->High = Wrap.To;
	L->Turns = Wrap.Turns;
	L->Phase = Wrap.Phase;
	L->Sense = Wrap.Sense;
	L->Age = -Wrap.Delay;
	L->Flight = FMath::Max(0.05f, Wrap.Seconds);
	L->Thick = Wrap.Thick;
	L->bFine = Wrap.bFine;
	L->Load = 1.2f;
	L->WantLoad = 0.35f;
	L->Nodes = Fiber::CoilNodes;
	for (int32 I = 0; I < L->Nodes; ++I) { L->P[I] = L->Q[I] = Wrap.Body->GetActorLocation(); }
	return L->Id;
}

void AFiberLoom::LetGo(FStrand& L, float Life, bool bNear, bool bFar, const FVector& Kick)
{
	using namespace PowerArt;
	if (L.Loose >= 0.f) { return; }
	L.Loose = 0.f;
	L.Life = FMath::Max(0.15f, Life);
	L.bKeepNear = bNear;
	L.bKeepFar = bFar;
	L.WantLoad = 0.35f;
	L.Load = FMath::Max(L.Load, 1.1f); // the last of it flares as it goes
	if (L.Age <= 0.f) { L.Id = 0; return; } // never left the hand
	const int32 N = L.Nodes;
	const FVector Way = (L.P[N - 1] - L.P[0]).GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
	const FVector X = (Way ^ FVector(0.2, 0.1, 0.95)).GetSafeNormal(SMALL_NUMBER, FVector::RightVector), Y = Way ^ X;
	const float Long = float(FVector::Dist(L.P[0], L.P[N - 1])), Lash = 340.f * FMath::Clamp(Long / 900.f, 0.12f, 1.f);
	constexpr float Beat = 1.f / 60.f;
	for (int32 I = 0; I < N; ++I)
	{
		const float U = float(I) / (N - 1);
		if (I) { L.Rest[I] = float(FVector::Dist(L.P[I], L.P[I - 1])) * 1.02f; }
		// Stored tension comes out as a whip running to the end that holds.
		FVector V = Kick;
		if (!L.bCoil)
		{
			const float Free = bFar ? 1.f - U : bNear ? U : FMath::Abs(U * 2.f - 1.f);
			const FVector Back = bFar ? Way : bNear ? -Way : (U < 0.5f ? Way : -Way);
			V += Back * (FMath::Clamp(Long * 0.9f, 120.f, 1500.f) * FMath::Pow(Free, 0.7f));
			V += (X * FMath::Sin(U * 9.f + L.Seed) + Y * FMath::Cos(U * 7.f + L.Seed * 2.f)) * (Lash * (0.3f + Free));
		}
		else if (const ACharacter* Held = L.Body.Get())
		{
			// A band springs open: it widens in one smooth sweep and unwinds as it goes.
			const FVector Out = FVector::VectorPlaneProject(L.P[I] - L.Core, L.Axis).GetSafeNormal(SMALL_NUMBER, Held->GetActorForwardVector());
			V += Out * (330.f + 110.f * FMath::Sin(I * 0.33f + L.Seed)) + L.Axis * (110.f * FMath::Sin(I * 0.21f + L.Seed * 2.f)) + (L.Axis ^ Out) * (L.Sense * 190.f * U);
		}
		L.Q[I] = L.P[I] - V * Beat;
	}
	L.ShakeTime = 0.f;
	// Threads that come away and drift.
	const int32 Count = L.IsReeled() ? 2 : L.bCoil ? 3 : L.bFine ? 6 : 1; // a few: many together are only noise
	for (int32 K = 0; K < Count; ++K)
	{
		const int32 I = FMath::Min(N - 1, int32(Rnd(L.Seed + K * 3) * N));
		Fray(L.P[I], (L.P[I] - L.Q[I]).GetSafeNormal() * 0.5 + FVector(0, 0, 0.35), 1, 190.f, L.bFine ? 34.f : 26.f);
	}
}

void AFiberLoom::Release(int32& Id, float Life, bool bHandHolds, const FVector& Kick)
{
	if (FStrand* L = Find(Id)) { LetGo(*L, Life, bHandHolds, !bHandHolds, Kick); }
	Id = 0;
}

void AFiberLoom::Tear(int32& Id, const FVector& Kick, float Life)
{
	if (FStrand* L = Find(Id)) { LetGo(*L, Life, false, false, Kick); }
	Id = 0;
}

void AFiberLoom::SetLoad(int32 Id, float Load) { if (FStrand* L = Find(Id); L && L->Loose < 0.f) { L->WantLoad = Load; } }
void AFiberLoom::SetSlack(int32 Id, float Centimetres) { if (FStrand* L = Find(Id)) { L->WantSlack = Centimetres; } }
void AFiberLoom::Pluck(int32 Id, float Amplitude) { if (FStrand* L = Find(Id)) { L->Shake = FMath::Max(L->Shake, Amplitude); } }
bool AFiberLoom::HasStruck(int32 Id) const { const FStrand* L = Find(Id); return L && L->bStruck; }
FVector AFiberLoom::GetTip(int32 Id) const { const FStrand* L = Find(Id); return L ? L->P[L->Nodes - 1] : FVector::ZeroVector; }

void AFiberLoom::Fray(const FVector& At, const FVector& Way, int32 Count, float Speed, float Length)
{
	using namespace PowerArt;
	for (int32 I = 0; I < Count; ++I)
	{
		FThread& T = Threads[NextThread];
		NextThread = (NextThread + 1) % Threads.Num();
		const int32 S = T.Seed = (T.Seed * 31 + NextThread * 7 + I) % 4999;
		const float Z = 2.f * Rnd(S) - 1.f;
		const FVector Any = Circle(Rnd(S + 1) * 6.283f) * FMath::Sqrt(1.f - Z * Z) + Up * Z;
		T.At = At;
		T.Speed = (Way + Any * 0.8f) * (Speed * (0.35f + 0.9f * Rnd(S + 2)));
		T.Way = (Any + Way * 0.5f).GetSafeNormal(SMALL_NUMBER, Up);
		T.Age = 0.f;
		T.Life = 0.45f + 0.75f * Rnd(S + 3);
		T.Length = Length * (0.45f + 0.9f * Rnd(S + 4));
	}
}

float AFiberLoom::FHull::Reach(float Angle, float Height) const
{
	float Sn, Cs, Far = 8.f;
	FMath::SinCos(&Sn, &Cs, Angle);
	for (int32 I = 0; I < Num; ++I)
	{
		const FVector4f& K = Knob[I];
		// An arm held out stays out: the strand passes under it, close to the body.
		if (FMath::Square(K.X) + FMath::Square(K.Y) > Loose * Loose) { continue; }
		const float D = Height - K.Z;
		Far = FMath::Max(Far, K.X * Cs + K.Y * Sn + K.W - D * D * 0.017f);
	}
	return Far;
}

const AFiberLoom::FHull* AFiberLoom::Outline(const ACharacter* Body)
{
	for (const FHull& H : Hulls) { if (H.Body == Body) { return &H; } }
	const USkeletalMeshComponent* Skin = Body ? Body->GetMesh() : nullptr;
	if (!Skin || Hulls.Num() >= 16) { return nullptr; }
	struct FJoint { FName A, B; float Mix, Radius; };
	static const FJoint Joints[] = {
		{ TEXT("spine_01"), NAME_None, 0.f, 18.f }, { TEXT("spine_03"), NAME_None, 0.f, 20.f }, { TEXT("spine_05"), NAME_None, 0.f, 21.f },
		{ TEXT("upperarm_l"), NAME_None, 0.f, 12.5f }, { TEXT("upperarm_r"), NAME_None, 0.f, 12.5f },
		{ TEXT("upperarm_l"), TEXT("lowerarm_l"), 0.5f, 11.f }, { TEXT("upperarm_r"), TEXT("lowerarm_r"), 0.5f, 11.f },
		{ TEXT("lowerarm_l"), NAME_None, 0.f, 9.5f }, { TEXT("lowerarm_r"), NAME_None, 0.f, 9.5f },
		{ TEXT("lowerarm_l"), TEXT("hand_l"), 0.55f, 9.f }, { TEXT("lowerarm_r"), TEXT("hand_r"), 0.55f, 9.f },
		{ TEXT("hand_l"), NAME_None, 0.f, 8.f }, { TEXT("hand_r"), NAME_None, 0.f, 8.f },
		{ TEXT("thigh_l"), NAME_None, 0.f, 15.f }, { TEXT("thigh_r"), NAME_None, 0.f, 15.f },
		{ TEXT("thigh_l"), TEXT("calf_l"), 0.5f, 13.f }, { TEXT("thigh_r"), TEXT("calf_r"), 0.5f, 13.f },
		{ TEXT("calf_l"), NAME_None, 0.f, 11.f }, { TEXT("calf_r"), NAME_None, 0.f, 11.f },
		{ TEXT("calf_l"), TEXT("foot_l"), 0.55f, 11.f }, { TEXT("calf_r"), TEXT("foot_r"), 0.55f, 11.f },
		{ TEXT("head"), NAME_None, 0.f, 14.f }, { TEXT("neck_01"), NAME_None, 0.f, 12.f } };
	FHull& H = Hulls.AddDefaulted_GetRef();
	H.Body = Body;
	const FVector Hip = Skin->GetSocketLocation(TEXT("pelvis")), Neck = Skin->GetSocketLocation(TEXT("neck_01"));
	const float Scale = float(Body->GetActorScale3D().Z);
	H.Z = (Neck - Hip).GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	H.X = FVector::VectorPlaneProject(Body->GetActorForwardVector(), H.Z).GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
	H.Y = H.Z ^ H.X;
	H.Root = Hip;
	H.Bottom = -88.f * Scale;
	H.Loose = 34.f * Scale;
	H.Top = 82.f * Scale;
	for (const FJoint& J : Joints)
	{
		FVector P = Skin->GetSocketLocation(J.A);
		if (J.B != NAME_None) { P = FMath::Lerp(P, Skin->GetSocketLocation(J.B), J.Mix); }
		P -= Hip;
		H.Knob[H.Num++] = FVector4f(P | H.X, P | H.Y, P | H.Z, J.Radius * Scale);
	}
	return &H;
}

void AFiberLoom::Strike(FStrand& L)
{
	L.bStruck = true;
	const float Long = float(FVector::Dist(L.A, L.B));
	L.Shake = FMath::Clamp(Long * 0.016f, 3.f, 13.f) * (L.bFine ? 1.f : 0.8f);
	L.ShakeTime = 0.f;
	L.Load = 1.5f;
	if (L.To.Line || L.Roots <= 0.f) { return; }
	const FVector Out = L.To.Frame().TransformVectorNoScale(L.Normal);
	Fray(L.B, Out, L.bFine ? 9 : 2, 330.f, 14.f);
	for (FRoot& R : Fringes)
	{
		if (R.Size > 0.f) { continue; }
		R = FRoot();
		R.At = L.To;
		R.Normal = L.Normal;
		const FVector Back = ((L.A - L.B).GetSafeNormal() + Out * 0.45).GetSafeNormal(SMALL_NUMBER, Out);
		R.Pull = L.To.Frame().InverseTransformVectorNoScale(Back);
		R.Size = L.Roots;
		R.Curve = L.Curve;
		R.Thick = FMath::Max(0.8f, L.Thick);
		R.Line = L.Id;
		R.Seed = L.Seed;
		R.Left = 1.f;
		R.bFine = L.bFine;
		return;
	}
}

void AFiberLoom::Span(FStrand& L) const
{
	using namespace Fiber;
	const int32 N = L.Nodes;
	const float T = L.Age, After = T - L.Flight;
	const float Out = After >= 0.f ? 1.f : 1.f - FMath::Square(1.f - Clamp01(T / L.Flight));
	const FVector Tip = FMath::Lerp(L.A, L.B, double(Out));
	const float Long = FMath::Max(1.f, float(FVector::Dist(L.A, Tip)));
	const FVector Way = (Tip - L.A) / Long;
	const FVector X = (Way ^ FVector(0.02, 0.05, 1)).GetSafeNormal(SMALL_NUMBER, FVector::RightVector), Y = X ^ Way;
	// In the air the line is loose: it corkscrews behind the head and lashes. Contact pulls it straight from the far end.
	const float Whip = FMath::Clamp(Long * 0.032f, 5.f, 28.f) * (After < 0.f ? 1.f : FMath::Exp(-After / 0.05f));
	const float Turns = FMath::Clamp(Long / 320.f, 1.25f, 5.f) * 2.f * PI;
	const float Sag = FMath::Sqrt(0.375f * Long * FMath::Max(0.f, L.Slack));
	// The jolt runs back to the hand and out again, dying as it goes.
	const float Run = After / 0.085f, Beat = FMath::Fmod(FMath::Max(0.f, Run), 2.f), At = Beat < 1.f ? 1.f - Beat : Beat - 1.f;
	const float Jolt = After < 0.f ? 0.f : FMath::Clamp(Long * 0.022f, 4.f, 21.f) * FMath::Exp(-After * 6.5f);
	const float Reach = FMath::Clamp(75.f / Long, 0.06f, 0.4f);
	const float Side = L.Shake * FMath::Sin(L.ShakeTime * 107.f), Side2 = L.Shake * 0.45f * FMath::Sin(L.ShakeTime * 171.f + 1.f);
	const FVector Swing = X * FMath::Cos(float(L.Seed)) + Y * FMath::Sin(float(L.Seed)), Across = Way ^ Swing;
	for (int32 I = 0; I < N; ++I)
	{
		const float U = Spread(I, N, L.bFine), Free = After < 0.f ? 1.f : 1.f - U * U * U * U;
		FVector P = FMath::Lerp(L.A, Tip, double(U));
		P.Z -= Sag * 4.f * U * (1.f - U);
		if (Whip > 0.2f)
		{
			const float Ang = U * Turns - T * 60.f + L.Seed;
			P += (X * FMath::Cos(Ang) + Y * FMath::Sin(Ang)) * (Whip * FMath::Pow(U, 1.3f) * Free);
			P += Swing * (Whip * 0.9f * FMath::Sin(U * 6.5f - T * 34.f) * U * Free);
		}
		if (Jolt > 0.2f)
		{
			const float D = (U - At) / Reach;
			P += (Y * 0.85f + X * 0.5f) * (Jolt * FMath::Exp(-D * D) * FMath::Min(1.f, 6.f * FMath::Min(U, 1.f - U)));
		}
		P += Swing * (Side * FMath::Sin(PI * U)) + Across * (Side2 * FMath::Sin(2.f * PI * U));
		L.Q[I] = L.P[I];
		L.P[I] = P;
	}
}

void AFiberLoom::Wind(FStrand& L, const FHull& H) const
{
	using namespace Fiber;
	const int32 N = L.Nodes;
	L.Core = H.Root;
	L.Axis = H.Z;
	const float Grown = Clamp01(L.Age / L.Flight);
	const float Tight = Ease((L.Age - L.Flight * 0.45f) / 0.2f);
	// Overshoots as it bites, then strains with whatever it holds.
	const float Bite = 1.f - 0.07f * FMath::Exp(-FMath::Square((L.Age - L.Flight * 0.45f - 0.2f) / 0.06f));
	const float Strain = L.Shake * 0.35f * FMath::Sin(L.ShakeTime * 41.f + L.Seed);
	float Far[MaxNodes];
	for (int32 I = 0; I < N; ++I)
	{
		const float U = FMath::Min(Grown, float(I) / (N - 1));
		const float Angle = L.Phase + L.Sense * U * L.Turns * 2.f * PI;
		Far[I] = H.Reach(Angle, FMath::Lerp(H.Bottom, H.Top, FMath::Lerp(L.Low, L.High, U)));
	}
	for (int32 Pass = 0; Pass < 2; ++Pass)
	{
		float Last = Far[0];
		for (int32 I = 1; I + 1 < N; ++I)
		{
			const float Mean = FMath::Max(Far[I], 0.25f * Last + 0.5f * Far[I] + 0.25f * Far[I + 1]);
			Last = Far[I];
			Far[I] = Mean;
		}
	}
	for (int32 I = 0; I < N; ++I)
	{
		const float U = FMath::Min(Grown, float(I) / (N - 1));
		const float Angle = L.Phase + L.Sense * U * L.Turns * 2.f * PI;
		const float Wide = 1.f + (1.f - Tight) * (0.7f + 0.25f * FMath::Sin(Angle * 1.5f + L.Seed));
		const float R = Far[I] * Wide * Bite + 1.6f + Strain;
		const float High = FMath::Lerp(H.Bottom, H.Top, FMath::Lerp(L.Low, L.High, U)) + 1.6f * FMath::Sin(Angle * 1.3f + L.Seed);
		L.Q[I] = L.P[I];
		L.P[I] = H.Root + H.X * (R * FMath::Cos(Angle)) + H.Y * (R * FMath::Sin(Angle)) + H.Z * High;
	}
}

void AFiberLoom::Reel(FStrand& L) const
{
	using namespace Fiber;
	const int32 N = L.Nodes;
	// It runs back in along the way it went, the cut end dropping and whipping a little.
	const FVector Tip = FMath::Lerp(L.A, L.B, double(FMath::Max(0.03f, 1.f - Ease(L.Loose / (0.9f * L.Life)))));
	const float Long = FMath::Max(1.f, float(FVector::Dist(L.A, Tip)));
	const FVector Way = (Tip - L.A) / Long;
	const FVector X = (Way ^ FVector(0.02, 0.05, 1)).GetSafeNormal(SMALL_NUMBER, FVector::RightVector), Y = X ^ Way;
	const float Whip = FMath::Min(Long * 0.05f, 15.f) * Ease(L.Loose / 0.08f);
	for (int32 I = 0; I < N; ++I)
	{
		const float U = Spread(I, N, L.bFine), Ang = U * 5.5f - L.Loose * 24.f + L.Seed;
		L.Q[I] = L.P[I];
		L.P[I] = FMath::Lerp(L.A, Tip, double(U)) + (X * FMath::Cos(Ang) + Y * FMath::Sin(Ang)) * (Whip * U * U);
		L.P[I].Z -= Whip * 1.4f * U * U;
	}
}

void AFiberLoom::Fall(FStrand& L, float Dt) const
{
	using namespace PowerArt;
	if (L.IsReeled()) { Reel(L); return; }
	const int32 N = L.Nodes;
	const int32 Steps = FMath::Clamp(FMath::CeilToInt(Dt * 60.f), 1, 4);
	const float H = 1.f / 60.f; // the history is kept in sixtieths, so frame rate does not change the motion
	const float Portion = FMath::Min(1.f, Dt * 60.f / Steps);
	const float Drag = FMath::Pow(L.bCoil ? 0.93f : 0.9f, Portion);
	for (int32 S = 0; S < Steps; ++S)
	{
		for (int32 I = 0; I < N; ++I)
		{
			const float W = I * 0.31f + L.Loose * 7.f + L.Seed;
			const FVector Pull = FVector(FMath::Sin(W) * 170., FMath::Cos(W * 1.3f) * 170., -210. + 130. * FMath::Sin(W * 0.7f)) * (H * H * Portion);
			const FVector V = (L.P[I] - L.Q[I]) * Drag + Pull;
			L.P[I] += V * Portion;
			L.Q[I] = L.P[I] - V;
		}
		if (L.bCoil) { continue; } // a band flying open is held by nothing
		// It is a springy bundle, not a chain: sharp bends open again.
		FVector Last = L.P[0];
		for (int32 I = 1; I + 1 < N; ++I)
		{
			const FVector Mid = FMath::Lerp(Last, L.P[I + 1], double(L.Rest[I] / FMath::Max(L.Rest[I] + L.Rest[I + 1], 0.01f)));
			Last = L.P[I];
			L.P[I] = FMath::Lerp(L.P[I], Mid, double(0.24f * Portion));
		}
		for (int32 Pass = 0; Pass < 5; ++Pass)
		{
			if (L.bKeepNear) { L.P[0] = L.A; }
			if (L.bKeepFar) { L.P[N - 1] = L.B; }
			for (int32 I = 1; I < N; ++I)
			{
				const FVector D = L.P[I] - L.P[I - 1];
				const double Long = D.Size();
				const double Room = L.Rest[I];
				if (Long <= Room || Long < 0.01) { continue; }
				const FVector Fix = D * (0.5 * (Long - Room) / Long);
				L.P[I - 1] += Fix;
				L.P[I] -= Fix;
			}
		}
	}
}

void AFiberLoom::Tick(float Dt)
{
	Super::Tick(Dt);
	using namespace Fiber;
	int32 Live = 0;
	Hulls.Reset();

	// Coils first: other lines hang on them.
	for (FStrand& L : Strands)
	{
		if (!L.Id) { continue; }
		L.Age += Dt;
		L.ShakeTime += Dt;
		if (L.Loose >= 0.f && (L.Loose += Dt) >= L.Life) { L.Id = 0; continue; }
		++Live;
		L.Load = FMath::FInterpTo(L.Load, L.WantLoad, Dt, L.WantLoad > L.Load ? 14.f : L.Loose < 0.f ? 5.f : 16.f);
		L.Slack = FMath::FInterpTo(L.Slack, L.WantSlack, Dt, 12.f);
		L.Shake *= FMath::Exp(-4.2f * Dt);
		if (!L.bCoil || L.Loose >= 0.f) { continue; }
		const ACharacter* Body = L.Body.Get();
		if (!Body || Body->IsActorBeingDestroyed() || !Body->GetMesh() || !Body->GetMesh()->IsVisible()) { LetGo(L, 0.8f, false, false, FVector::ZeroVector); continue; }
		if (const FHull* H = Outline(Body)) { Wind(L, *H); }
	}
	for (FStrand& L : Strands)
	{
		if (!L.Id || (L.bCoil && L.Loose < 0.f)) { continue; }
		if (!L.bCoil)
		{
			const bool bNearLost = L.From.IsLost() || (L.From.Line && !Find(L.From.Line)), bFarLost = L.To.IsLost() || (L.To.Line && !Find(L.To.Line));
			if (!bNearLost) { L.A = Place(L.From); }
			if (!bFarLost) { L.B = Place(L.To); }
			if (L.Loose < 0.f)
			{
				if (bNearLost || bFarLost) { LetGo(L, 0.8f, !bNearLost, !bFarLost && bNearLost, FVector::ZeroVector); if (!L.Id) { continue; } }
				else if (L.Hold > 0.f && L.Age > L.Flight + L.Hold) { LetGo(L, 0.95f, false, true, FVector::ZeroVector); }
			}
		}
		if (L.Age <= 0.f) { continue; }
		if (L.Loose >= 0.f) { Fall(L, Dt); continue; }
		if (!L.bStruck && L.Age >= L.Flight) { Strike(L); }
		Span(L);
	}
	for (FRoot& R : Fringes)
	{
		if (R.Size <= 0.f) { continue; }
		R.Age += Dt;
		const FStrand* L = Find(R.Line);
		++Live;
		if (R.At.IsLost()) { R.Left = FMath::Min(R.Left, 0.2f); }
		if (!L || L->Loose > 0.35f || R.At.IsLost()) { R.Left -= Dt; }
		if (R.Left <= 0.f || (R.At.bHeld && !R.At.Part.IsValid())) { R.Size = 0.f; }
	}
	for (FThread& T : Threads)
	{
		if (T.Age >= T.Life) { continue; }
		++Live;
		T.Age += Dt;
		T.Speed *= FMath::Exp(-3.4f * Dt);
		T.Speed.Z -= 95.f * Dt;
		const float W = T.Age * 4.f + T.Seed;
		T.At += (T.Speed + FVector(FMath::Sin(W) * 34.f, FMath::Cos(W * 0.8f) * 34.f, 12.f * FMath::Sin(W * 1.7f))) * Dt;
		T.Way = (T.Way + FVector(FMath::Cos(W * 1.1f), FMath::Sin(W), FMath::Sin(W * 0.6f)) * (1.3f * Dt)).GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	}
	if (Live == 0 && bEmpty && WarmUp <= 0) { return; }
	// Vertices are kept near the action, so that they stay precise anywhere in the city.
	const APawn* Pawn = UGameplayStatics::GetPlayerPawn(this, 0);
	if (bEmpty && Pawn) { SetActorLocation(Pawn->GetActorLocation()); }
	// The mesh is never hidden, which would throw its buffers away: with nothing left it is handed an empty frame.
	if (Draw()) { bEmpty = Live == 0; }
}

bool AFiberLoom::Draw()
{
	using namespace Fiber;
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	FFiberFrame* Frame = Mesh->Open();
	if (!Cam || !Frame) { return false; }
	TRACE_CPUPROFILER_EVENT_SCOPE(FiberDraw);
	const FRotationMatrix Axes(Cam->GetCameraRotation());
	FFiberPen Base;
	Base.F = Frame;
	Base.Origin = GetActorLocation();
	Base.Eye = FVector3f(Cam->GetCameraLocation() - Base.Origin);
	Base.Right = FVector3f(Axes.GetUnitAxis(EAxis::Y));
	Base.Up = FVector3f(Axes.GetUnitAxis(EAxis::Z));
	int32 Wide = 1600, High = 900;
	if (const APlayerController* PC = Cam->GetOwningPlayerController()) { PC->GetViewportSize(Wide, High); }
	Base.Focal = 0.5f * Wide / FMath::Tan(FMath::DegreesToRadians(Cam->GetFOVAngle() * 0.5f));

	// Hand out a stretch of the buffers to each piece, then fill them all at once.
	struct FJob { const FStrand* Line; const FRoot* Root; FFiberPen Pen; };
	TArray<FJob, TInlineAllocator<PoolLines + PoolFringes>> Jobs;
	FFiberPen Next = Base;
	const auto Book = [&](const FStrand* Line, const FRoot* Root, const FBudget& B)
	{
		if (Next.V + B.V > FFiberFrame::MaxVertices || Next.S + B.S > FFiberFrame::MaxSolid || Next.G + B.G > FFiberFrame::MaxGlow) { return; }
		FFiberPen Pen = Next;
		Pen.VEnd = Next.V + B.V; Pen.SEnd = Next.S + B.S; Pen.GEnd = Next.G + B.G;
		Next.V = Pen.VEnd; Next.S = Pen.SEnd; Next.G = Pen.GEnd;
		Jobs.Add({ Line, Root, Pen });
	};
	FBox Box(ForceInit);
	for (const FStrand& L : Strands)
	{
		if (!L.Id || L.Age <= 0.f) { continue; }
		Book(&L, nullptr, Cost(Drawn(L.Nodes, L.bCoil, L.Loose >= 0.f), L.bFine, L.bCoil, L.Loose >= 0.f));
		for (int32 I = 0; I < L.Nodes; I += 6) { Box += L.P[I] - Base.Origin; }
		Box += L.P[L.Nodes - 1] - Base.Origin;
	}
	for (const FRoot& R : Fringes)
	{
		if (R.Size <= 0.f) { continue; }
		Book(nullptr, &R, RootCost(R.bFine));
		Box += Place(R.At) - Base.Origin;
	}
	ParallelFor(Jobs.Num(), [&](int32 I)
	{
		FJob& J = Jobs[I];
		if (J.Line) { Weave(*J.Line, J.Pen); }
		else { Fringe(*J.Root, J.Pen); }
		// What it did not need draws nothing.
		FMemory::Memzero(&Frame->Solid[0] + J.Pen.S, (J.Pen.SEnd - J.Pen.S) * sizeof(uint32));
		FMemory::Memzero(&Frame->Glow[0] + J.Pen.G, (J.Pen.GEnd - J.Pen.G) * sizeof(uint32));
	}, Jobs.Num() < 6 ? EParallelForFlags::ForceSingleThread : EParallelForFlags::None);

	Next.VEnd = FFiberFrame::MaxVertices; Next.SEnd = FFiberFrame::MaxSolid; Next.GEnd = FFiberFrame::MaxGlow;
	for (const FThread& T : Threads)
	{
		if (T.Age >= T.Life) { continue; }
		const float U = T.Age / T.Life;
		const FVector3f At(T.At - Base.Origin), Way(T.Way);
		const FVector3f Side = (Way ^ FVector3f(0.3f, 0.2f, 0.9f)).GetSafeNormal(SMALL_NUMBER, FVector3f::RightVector), Out = Way ^ Side;
		const float Curl = 0.55f + 0.5f * Rnd(T.Seed);
		Next.Hair(ThreadNodes, 0.42f, Rnd(T.Seed + 1), FColor(uint8(90.f * (1.f - U)), uint8(255.f * Ease((U - 0.55f) / 0.45f)), 50, 235), 0.4f, [&](float K)
		{
			const float A = (K - 0.5f) * PI * Curl * 1.7f;
			return At + (Way * FMath::Sin(A) + Side * (FMath::Cos(A) - 1.f) + Out * (0.22f * FMath::Sin(K * 6.f + T.Seed))) * (T.Length * 0.5f / FMath::Max(Curl, 0.3f));
		});
		Box += T.At - Base.Origin;
	}
	if (Next.V == 0 && WarmUp > 0)
	{
		// Before the first shot two triangles without a surface are drawn, so that the materials are ready when it comes.
		--WarmUp;
		if (const APawn* Pawn = UGameplayStatics::GetPlayerPawn(this, 0)) { Box += Pawn->GetActorLocation() - Base.Origin; }
		const int32 A = Next.Vertex(FVector3f::ZeroVector, Base.Up, Base.Right, 0.f, 0.f, 0.f, 1.f, FColor(0, 0, 0, 0));
		Next.Tri(A, A, A);
		Next.GlowTri(A, A, A);
	}
	Frame->Vertices = Next.V;
	Frame->SolidIndices = Next.S;
	Frame->GlowIndices = Next.G;
	return Mesh->Submit(Frame, Box.IsValid ? Box.ExpandBy(130.) : FBox(FVector(-100.), FVector(100.)));
}
