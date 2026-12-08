using UnrealBuildTool;
using System.Collections.Generic;

public class VesperaUE5EditorTarget : TargetRules
{
	public VesperaUE5EditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V5;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_5;
		ExtraModuleNames.Add("VesperaUE5");
	}
}
