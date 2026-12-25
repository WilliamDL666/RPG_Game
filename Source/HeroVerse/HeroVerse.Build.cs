using UnrealBuildTool;

public class HeroVerse : ModuleRules
{
	public HeroVerse(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		// Every file on its own: glued together, helpers with the same name in two files clash, and which files are glued changes with every edit.
		bUseUnity = false;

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
