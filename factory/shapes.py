"""Build equipment from USD primitives (boxes, cylinders, ...). No external 3D assets needed."""
from pxr import Gf, Sdf, UsdGeom, UsdLux, UsdShade


class Node:
    """A handle on one prim that we move, recolor or hide every frame."""

    def __init__(self, prim, translate, rotate, scale):
        self.prim, self._t, self._r, self._s = prim, translate, rotate, scale
        self._visible, self._color = True, None

    def pos(self, x, y, z):
        self._t.Set(Gf.Vec3d(float(x), float(y), float(z)))

    def rot(self, rx, ry, rz):
        self._r.Set(Gf.Vec3f(float(rx), float(ry), float(rz)))

    def scale(self, sx, sy, sz):
        self._s.Set(Gf.Vec3f(float(sx), float(sy), float(sz)))

    def show(self, on=True):
        if on != self._visible:
            self._visible = on
            UsdGeom.Imageable(self.prim).GetVisibilityAttr().Set("inherited" if on else "invisible")

    def color(self, rgb):
        if rgb != self._color:
            self._color = rgb
            UsdGeom.Gprim(self.prim).GetDisplayColorAttr().Set([Gf.Vec3f(*rgb)])


class Kit:
    """Shape helpers on one stage. Units are meters and Z is up."""

    def __init__(self, stage):
        self.stage, self._materials = stage, {}
        UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
        UsdGeom.SetStageMetersPerUnit(stage, 1.0)
        UsdGeom.Xform.Define(stage, "/World")
        UsdGeom.Scope.Define(stage, "/World/Looks")

    # ---- materials ------------------------------------------------------------------
    def material(self, color, rough=0.55, metal=0.0, opacity=1.0, emissive=None):
        key = (tuple(color), rough, metal, opacity, tuple(emissive) if emissive else None)
        if key not in self._materials:
            path = "/World/Looks/M%03d" % len(self._materials)
            material = UsdShade.Material.Define(self.stage, path)
            shader = UsdShade.Shader.Define(self.stage, path + "/Shader")
            shader.CreateIdAttr("UsdPreviewSurface")
            shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
            shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(rough)
            shader.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(metal)
            shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(opacity)
            if emissive:
                shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*emissive))
            material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
            self._materials[key] = material
        return self._materials[key]

    # ---- shapes ---------------------------------------------------------------------
    def _finish(self, geom, pos, rot, scale, color, mat):
        xform = UsdGeom.Xformable(geom)
        t, r, s = xform.AddTranslateOp(), xform.AddRotateXYZOp(), xform.AddScaleOp()
        t.Set(Gf.Vec3d(*map(float, pos)))
        r.Set(Gf.Vec3f(*map(float, rot)))
        s.Set(Gf.Vec3f(*map(float, scale)))
        node = Node(geom.GetPrim(), t, r, s)
        if mat is not None:
            UsdShade.MaterialBindingAPI.Apply(geom.GetPrim()).Bind(mat)
        elif color is not None:
            node.color(tuple(color))
        return node

    def group(self, path, pos=(0, 0, 0), rot=(0, 0, 0)):
        return self._finish(UsdGeom.Xform.Define(self.stage, path), pos, rot, (1, 1, 1), None, None)

    def box(self, path, size, pos=(0, 0, 0), color=None, mat=None, rot=(0, 0, 0)):
        geom = UsdGeom.Cube.Define(self.stage, path)
        geom.CreateSizeAttr(1.0)
        return self._finish(geom, pos, rot, size, color, mat)

    def cylinder(self, path, radius, height, pos=(0, 0, 0), axis="Z", color=None, mat=None, rot=(0, 0, 0)):
        geom = UsdGeom.Cylinder.Define(self.stage, path)
        geom.CreateRadiusAttr(1.0)
        geom.CreateHeightAttr(1.0)
        geom.CreateAxisAttr(axis)
        scale = {"X": (height, radius, radius), "Y": (radius, height, radius), "Z": (radius, radius, height)}[axis]
        return self._finish(geom, pos, rot, scale, color, mat)

    def cone(self, path, radius, height, pos=(0, 0, 0), color=None, mat=None, rot=(0, 0, 0)):
        geom = UsdGeom.Cone.Define(self.stage, path)
        geom.CreateRadiusAttr(1.0)
        geom.CreateHeightAttr(1.0)
        geom.CreateAxisAttr("Z")
        return self._finish(geom, pos, rot, (radius, radius, height), color, mat)

    def sphere(self, path, radius, pos=(0, 0, 0), color=None, mat=None, scale=(1, 1, 1)):
        geom = UsdGeom.Sphere.Define(self.stage, path)
        geom.CreateRadiusAttr(1.0)
        return self._finish(geom, pos, (0, 0, 0), tuple(radius * s for s in scale), color, mat)

    # ---- lights ---------------------------------------------------------------------
    def dome_light(self, intensity):
        light = UsdLux.DomeLight.Define(self.stage, "/World/Lights/Dome")
        light.CreateIntensityAttr(float(intensity))
        light.CreateColorAttr(Gf.Vec3f(0.92, 0.95, 1.0))
        light.GetPrim().CreateAttribute("visibleInPrimaryRay", Sdf.ValueTypeNames.Bool).Set(False)

    def ceiling_light(self, path, pos, size=(2.2, 1.2), intensity=14000.0):
        light = UsdLux.RectLight.Define(self.stage, path)          # a rect light shines along -Z: down
        light.CreateWidthAttr(float(size[0]))
        light.CreateHeightAttr(float(size[1]))
        light.CreateIntensityAttr(float(intensity))
        light.CreateColorAttr(Gf.Vec3f(1.0, 0.97, 0.92))
        UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(*map(float, pos)))
