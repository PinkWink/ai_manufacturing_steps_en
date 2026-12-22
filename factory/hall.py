"""The empty factory: the building, the lights and the lines painted on the floor."""
import numpy as np
from pxr import Gf, Usd, UsdGeom

BUILDING = "/Isaac/Environments/Simple_Warehouse/warehouse.usd"   # NVIDIA sample asset
HALL_POS, HALL_YAW, HALL_SCALE = (0.0, 1.5, 0.0), -90.0, 1.6

VIEWS = {   # name: (camera position, point it looks at)
    "overview": ((4.5, -21.5, 9.5), (4.5, 2.8, 2.8)),
    "floor": ((-13.0, -9.0, 6.0), (-4.0, 2.5, 0.5)),
}


def build_hall(kit):
    """Put the building on the stage. Returns True if the building asset could be loaded."""
    from isaacsim.storage.native import get_assets_root_path
    root = get_assets_root_path()
    indoor = bool(root)
    if indoor:
        prim = UsdGeom.Xform.Define(kit.stage, "/World/Hall").GetPrim()
        prim.GetReferences().AddReference(root + BUILDING)
        xform = UsdGeom.Xformable(prim)
        xform.ClearXformOpOrder()
        xform.AddTranslateOp().Set(Gf.Vec3d(*HALL_POS))
        xform.AddRotateZOp().Set(HALL_YAW)
        xform.AddScaleOp().Set(Gf.Vec3f(HALL_SCALE))
        _open_front(prim, xform)
        kit.dome_light(140.0)
        n = 0
        for x in np.arange(-15.0, 26.0, 5.0):                      # rows of ceiling lights
            for y in (-3.5, 3.0, 9.0):
                kit.ceiling_light(f"/World/Lights/Ceiling{n:02d}", (x, y, 9.5))
                n += 1
    else:                                                          # no asset server: a bare floor
        print("[factory] building asset not available, using a plain floor")
        kit.dome_light(650.0)
        kit.box("/World/Floor", (44, 26, 0.1), (4, 2, -0.05), mat=kit.material((0.16, 0.17, 0.19), rough=0.8))
    for i, y in enumerate((-1.55, 8.45)):                          # yellow lines of the safety aisle
        kit.box(f"/World/FloorMarks/Aisle{i}", (30, 0.1, 0.005), (-1, y, 0.003), color=(0.95, 0.8, 0.1))
    return indoor


def _open_front(prim, xform):
    """Hide the wall and the pillars on the camera side so we can look into the building."""
    bbox = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"])
    to_local = xform.ComputeLocalToWorldTransform(Usd.TimeCode.Default()).GetInverse()
    for child in prim.GetChildren():
        box = bbox.ComputeWorldBound(child).ComputeAlignedRange()
        if box.IsEmpty():
            continue
        a, b = to_local.Transform(box.GetMin()), to_local.Transform(box.GetMax())
        lo_x, hi_x = min(a[0], b[0]), max(a[0], b[0])              # in the asset's own coordinates
        if lo_x > 8.5 or ("Pillar" in child.GetName() and hi_x > 9.0):
            UsdGeom.Imageable(child).GetVisibilityAttr().Set("invisible")
