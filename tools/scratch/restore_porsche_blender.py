import sys
sys.path.insert(0, r"V:\VesperaStudio\Tools")
import rig_cars_for_ue5

porsche_cfg = [c for c in rig_cars_for_ue5.CARS if c["id"] == "SK_Porsche_911_GT3RS"][0]
meta = rig_cars_for_ue5.rig_and_export_car(porsche_cfg)
print("[RESTORE][BLENDER] Restored original SK_Porsche_911_GT3RS.fbx:", meta)
