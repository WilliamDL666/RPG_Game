using UnrealBuildTool;

public class HeroVerse : ModuleRules
{
	public HeroVerse(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[] {
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"EnhancedInput",
			"AIModule",
			"PhysicsCore",
			"RenderCore",
			"Niagara",
			"ProceduralMeshComponent",
			"SlateCore", "RHI",
			"Slate"
		});
	}
}
