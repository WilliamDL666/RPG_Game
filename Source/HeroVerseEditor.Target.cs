using UnrealBuildTool;
using System.Collections.Generic;

public class HeroVerseEditorTarget : TargetRules
{
	public HeroVerseEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V5;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_6;
		ExtraModuleNames.Add("HeroVerse");
	}
}
