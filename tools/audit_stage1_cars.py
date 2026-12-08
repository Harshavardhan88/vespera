import unreal

def main():
    cars = [
        "/Game/Vehicles/BMW_M4_GT3/SK_BMW_M4_GT3",
        "/Game/Vehicles/ApexF1_26/SK_ApexF1_26",
        "/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS",
    ]
    for path in cars:
        sk = unreal.EditorAssetLibrary.load_asset(path)
        if not sk:
            unreal.log_warning(f"Missing {path}")
            continue
        unreal.log(f"=== {sk.get_name()} ({path}) ===")
        for idx, slot in enumerate(sk.get_editor_property("materials")):
            mi = slot.get_editor_property("material_interface")
            sname = slot.get_editor_property("material_slot_name")
            if not mi:
                unreal.log(f"  [{idx}] {sname} -> None")
                continue
            pkg = mi.get_outer().get_name()
            cls = mi.get_class().get_name()
            sm = mi.get_editor_property("shading_model") if isinstance(mi, unreal.Material) else "MI"
            bm = mi.get_editor_property("blend_mode") if isinstance(mi, unreal.Material) else "MI"
            params = []
            if isinstance(mi, unreal.Material):
                try:
                    params = list(unreal.MaterialEditingLibrary.get_scalar_parameter_names(mi))
                except Exception:
                    pass
            unreal.log(f"  [{idx}] slot={sname} | asset={mi.get_name()} ({cls}) | pkg={pkg} | sm={sm} bm={bm} | scalars={params}")

if __name__ == "__main__":
    main()
