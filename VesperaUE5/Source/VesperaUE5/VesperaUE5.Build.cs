using UnrealBuildTool;

public class VesperaUE5 : ModuleRules
{
	public VesperaUE5(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicIncludePaths.Add(ModuleDirectory);

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"EnhancedInput",
			"PhysicsCore",
			"Chaos",
			"ChaosVehicles",
			"KinetiForge",
			"AsyncTickPhysics",
			"FMODStudio",
			"Niagara",
			"AIModule",
			"Json",
			"JsonUtilities",
			"Sockets",
			"Networking"
		});

		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"Slate",
			"SlateCore",
			"UMG",
			"RenderCore",
			"RHI"
		});
	}
}
