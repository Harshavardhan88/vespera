using UnrealBuildTool;
using System.Collections.Generic;

public class VesperaUE5Target : TargetRules
{
	public VesperaUE5Target(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V5;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_5;
		ExtraModuleNames.Add("VesperaUE5");
	}
}
