using UnrealBuildTool;

public class KinetiForgeTests : ModuleRules
{
	public KinetiForgeTests(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = ModuleRules.PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"Chaos",
			"ChaosSolverEngine",
			"PhysicsCore",
			"AsyncTickPhysics",
			"KinetiForge",
			"Projects"
		});

		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"Slate",
			"SlateCore",
			"InputCore"
		});
	}
}
