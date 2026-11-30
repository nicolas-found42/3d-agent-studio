# Scene kit reference

Browse the helpers and data available to a [scene script](../../../docs/learn.md#scene-scripts-and-the-scene-kit). Signatures omit the bound instance parameter.

## Module helpers

### `srgb_to_linear`

```python
def srgb_to_linear(c): ...
```

Return the linear-light value of a single sRGB channel. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

### `rgba`

```python
def rgba(value, alpha=1.0): ...
```

Return a linear RGBA tuple from a hex string, sRGB tuple, or grayscale number. A color with its own alpha overrides the alpha argument. Malformed hex raises `ValueError`. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

### `hsv`

```python
def hsv(h, s, v): ...
```

Return a six-digit hex color. Hue wraps at 1. Saturation and value range from 0 to 1. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

### `ease`

```python
def ease(t, kind='in_out', power=3.0): ...
```

Remap progress through the named curve after clamping it to 0–1. The supported names are linear, in, out, in_out, smooth, smoother, sine, expo_out, expo_in_out, back_out, and bounce_out. An unknown name raises `ValueError`. Power controls the in, out, and in_out curves. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

### `lerp`

```python
def lerp(a, b, t): ...
```

Return the linear blend of two numbers or vectors at progress t. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

### `segment`

```python
def segment(t, start, end): ...
```

Return progress within the interval from start to end, clamped to 0–1. A zero or reversed interval makes a step at end. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

### `catmull_rom`

```python
def catmull_rom(points, t, closed=False): ...
```

Return a Blender Vector on the uniform Catmull–Rom spline through the points. An open spline clamps progress to its endpoints. A closed spline wraps. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="TAU"></a>

### `TAU`

Circle constant equal to 2π radians. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="EASES"></a>

### `EASES`

Tuple of accepted names for easing. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="ArcSpline"></a>

### `ArcSpline`

```python
class ArcSpline:
    def __init__(self, points, closed=False, samples=400): ...
```

An arc-length lookup for a Catmull–Rom curve. Construct it with points, an optional closed flag, and a sample count. Call it with normalized distance to retrieve a point. Supply a nonempty point sequence. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="Reference"></a>

### `Reference`

```python
class Reference:
    def __init__(self, root, info): ...
```

Studio supplies these through the scene kit. Each record has id, kind, role, name, note, paths, and path (the first file or None). Video references also have times in seconds and video metadata. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="Kit"></a>

### `Kit`

```python
class Kit:
    def __init__(self, ctx): ...
```

Studio constructs this helper object for each scene from its internal job context. Scene scripts receive it from Blender through build(kit). [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

## `kit` attributes

<a id="kit.prompt"></a>

### `kit.prompt`

Prompt string from the normalized brief. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.brief"></a>

### `kit.brief`

Dictionary of normalized brief fields. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.seed"></a>

### `kit.seed`

Integer seed from the brief. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.rng"></a>

### `kit.rng`

Python random.Random seeded from the brief. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.fps"></a>

### `kit.fps`

Playback frames per second. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.seconds"></a>

### `kit.seconds`

Shot duration in seconds. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.frames"></a>

### `kit.frames`

Delivered frame count, equal to fps times seconds. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.loop"></a>

### `kit.loop`

Boolean indicating loop timing. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.orientation"></a>

### `kit.orientation`

Format name given in the brief. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.width"></a>

### `kit.width`

Master width in pixels while the scene script is building. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.height"></a>

### `kit.height`

Master height in pixels while the scene script is building. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.aspect"></a>

### `kit.aspect`

Width divided by height. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.scene"></a>

### `kit.scene`

Active bpy.types.Scene. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.references"></a>

### `kit.references`

List of attached Reference objects. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.assets"></a>

### `kit.assets`

Mapping from declared asset IDs to local asset manifests. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

## Time

<a id="kit.t"></a>

### `kit.t`

```python
def t(frame): ...
```

Convert a frame number to shot progress. Progress reaches 1 on the last frame for a non-loop or one frame after it for a loop. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.frame"></a>

### `kit.frame`

```python
def frame(t): ...
```

Convert shot progress to a frame number as a float. Fractional frames are preserved. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.key_frames"></a>

### `kit.key_frames`

```python
def key_frames(step=1): ...
```

Return frame numbers from 1 at the requested step. The list always includes the last frame available for keying, including the extra keyframe for a loop. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.wave"></a>

### `kit.wave`

```python
def wave(t, cycles=1, phase=0.0): ...
```

Return a sine wave in −1 to 1. Cycles sets the frequency over the shot. Phase is measured in cycles. Integer cycle counts give a matching loop pose. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.loop_noise"></a>

### `kit.loop_noise`

```python
def loop_noise(t, seed=0, cycles=1, octaves=2, scale=1.0): ...
```

Return repeatable fractal noise sampled on a circle. Seed selects the slice, scale sets the radius, and integer cycles repeat over the whole shot. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.noise"></a>

### `kit.noise`

```python
def noise(x, y=0.0, z=0.0, octaves=3, basis='PERLIN_NEW'): ...
```

Sample Blender fractal noise at x, y, and z. Set octaves for detail and basis to a Blender noise basis name. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.ease"></a>

### `kit.ease`

```python
def ease(t, kind='in_out', power=3.0): ...
```

Bound kit alias for [`ease`](#ease). [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.lerp"></a>

### `kit.lerp`

```python
def lerp(a, b, t): ...
```

Bound kit alias for [`lerp`](#lerp). [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.segment"></a>

### `kit.segment`

```python
def segment(t, start, end): ...
```

Bound kit alias for [`segment`](#segment). [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.color"></a>

### `kit.color`

```python
def color(value, alpha=1.0): ...
```

Bound kit alias for [`rgba`](#rgba). [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.hsv"></a>

### `kit.hsv`

```python
def hsv(h, s, v): ...
```

Bound kit alias for [`hsv`](#hsv). [Learn](../../../docs/learn.md#time-and-motion)

## Animation

<a id="kit.animate"></a>

### `kit.animate`

```python
def animate(target, path, fn, step=1, index=-1, interpolation='LINEAR'): ...
```

Key a Blender property using the value returned by fn at each sampled shot progress. The index selects an array channel, with −1 keying the whole property. Returns the target. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.key"></a>

### `kit.key`

```python
def key(target, path, keys, interpolation='BEZIER', index=-1): ...
```

Insert explicit (time, value) pairs on a Blender property and return the target. Integers and numbers greater than 1 are frame numbers. Floats up to 1 are normalized progress. Set interpolation and optionally an array index. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.spin"></a>

### `kit.spin`

```python
def spin(obj, axis='Z', turns=1.0, ease_kind='linear', offset_deg=0.0): ...
```

Return the object after keying a rotation around its local X, Y, or Z axis. Offset is in degrees. Whole turns match for loops. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.bob"></a>

### `kit.bob`

```python
def bob(obj, amplitude=0.1, cycles=1, axis='Z', phase=0.0): ...
```

Return the object after keying a sine-wave displacement from its current location on the named axis. Amplitude is in metres and phase is in cycles. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.pulse"></a>

### `kit.pulse`

```python
def pulse(material, low=0.0, high=5.0, cycles=1, phase=0.0): ...
```

Animate the emission strength between low and high and return the keyed shader socket. The material needs an Emission or Principled BSDF node. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.grow"></a>

### `kit.grow`

```python
def grow(obj, start=0.0, end=0.3, ease_kind='back_out', from_scale=0.0): ...
```

Return the object after animating it from the specified scale multiplier to its current scale between start and end. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.move"></a>

### `kit.move`

```python
def move(obj, points, start=0.0, end=1.0, ease_kind='in_out', closed=False): ...
```

Return the object after keying its location along a smooth path through the supplied points. Start and end are shot progress. Enable closed to wrap the path. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.visible"></a>

### `kit.visible`

```python
def visible(obj, start=0.0, end=1.0): ...
```

Return the object after keying viewport and render visibility. Both endpoints are included after rounding to a frame. [Learn](../../../docs/learn.md#time-and-motion)

## Collections

<a id="kit.collection"></a>

### `kit.collection`

```python
def collection(name): ...
```

Return the named Blender collection. Creates and links it to the scene if absent. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.empty"></a>

### `kit.empty`

```python
def empty(name='Empty', location=(0, 0, 0), display='PLAIN_AXES', size=0.5, collection=None): ...
```

Create and return a Blender empty with the given display type, display size, and location. A collection name or object controls where it is linked. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.parent"></a>

### `kit.parent`

```python
def parent(child, parent, keep_transform=True): ...
```

Set a Blender object parent and return the child. With keep_transform enabled, preserve the child’s world transform at the time of parenting. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.look_at"></a>

### `kit.look_at`

```python
def look_at(obj, target, up='Y'): ...
```

Rotate an object so its local −Z axis points toward the target. Up names the local up axis. Returns the object. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

## Materials

<a id="kit.material"></a>

### `kit.material`

```python
def material(
    name, color='#BBBBBB', roughness=0.5, metallic=0.0, emission=None, emission_strength=0.0,
    transmission=0.0, ior=1.45, alpha=1.0, subsurface=0.0, subsurface_radius=(1, 0.2, 0.1), coat=0.0,
    sheen=0.0, specular=0.5, bump=None, thin_wall=False
): ...
```

Return a Principled BSDF material. Color, roughness, metalness, and the other surface values map to shader inputs. Supply bump as (texture scale, strength) for procedural surface noise. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.bsdf"></a>

### `kit.bsdf`

```python
def bsdf(mat): ...
```

Return the first Principled BSDF node in the material. Raises `ValueError` if the material has none. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.glass"></a>

### `kit.glass`

```python
def glass(name='Glass', color='#FFFFFF', roughness=0.0, ior=1.45): ...
```

Return a fully transmissive Principled material. Roughness controls the transmission blur and ior sets the index of refraction. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.emissive"></a>

### `kit.emissive`

```python
def emissive(name='Emission', color='#FFFFFF', strength=5.0): ...
```

Return a material with a pure emission shader at the specified color and strength. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.flat"></a>

### `kit.flat`

```python
def flat(name='Flat', color='#FFFFFF'): ...
```

Return an unlit color material with emission strength 1. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.gradient_material"></a>

### `kit.gradient_material`

```python
def gradient_material(
    name, colors, axis='Z', low=0.0, high=1.0, roughness=0.5, emission_strength=0.0
): ...
```

Return a Principled material using a color ramp along the selected object-space axis between low and high. Set emission strength to use the ramp for emission as well. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.color_ramp"></a>

### `kit.color_ramp`

```python
def color_ramp(nt, colors, interpolation='LINEAR'): ...
```

Return a Color Ramp node in the given node tree. Supply equally spaced colors or (position, color) pairs. An empty list raises `ValueError`. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.procedural"></a>

### `kit.procedural`

```python
def procedural(name, kind='stone', colors=None, scale=1.0, roughness=None, bump=0.3): ...
```

Return a procedural surface material. Accepts stone, marble, wood, concrete, brushed_metal, rust, fabric, ground, sand, plastic, ceramic, terrazzo, bark, leaf, snow, lava, or water. The preset supplies colors and roughness unless you override them. An unknown kind raises `ValueError`. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.image"></a>

### `kit.image`

```python
def image(source, index=0, non_color=False): ...
```

Load a Blender image from a declared input. Index selects the file or video frame. Set non_color for data textures such as normal maps. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.file"></a>

### `kit.file`

```python
def file(source, index=0, filename=None, kinds=None): ...
```

Return the local Path for the reference or asset ID. Index selects a file or frame. Filename selects an asset file by name. Raises `ValueError` for an unknown ID, mismatched reference kind, or missing named file, and `IndexError` for an unavailable index. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.textured"></a>

### `kit.textured`

```python
def textured(
    name, source, scale=1.0, projection='BOX', bump=1.0, displacement=0.0, roughness=None, tint=None,
    metallic=None
): ...
```

Return a PBR material for a declared texture asset. The default box projection uses object coordinates and scale gives texture repeats per metre. An undeclared asset raises `ValueError`. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.image_material"></a>

### `kit.image_material`

```python
def image_material(name, source, index=0, emission=0.0, roughness=0.5, alpha=True): ...
```

Return a material that uses a declared image or video frame with the object’s UV coordinates. Alpha controls whether the image alpha is used. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.toon"></a>

### `kit.toon`

```python
def toon(name, color='#E0E0E0', shades=3, shadow='#303040'): ...
```

Return a material with banded shading in EEVEE and a diffuse fallback in Cycles. Shades sets the number of levels and shadow sets the dark color. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.assign"></a>

### `kit.assign`

```python
def assign(obj, mat, slot=None): ...
```

Set a mesh material and return the object. Supply a slot index to replace that slot, or omit it to replace all slots. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

## Geometry

<a id="kit.mesh"></a>

### `kit.mesh`

```python
def mesh(
    name, verts, faces, material=None, location=(0, 0, 0), rotation=(0, 0, 0), smooth=False,
    collection=None, ground=False, edges=()
): ...
```

Return a mesh object created from vertices, edges, and face indices. Ground marks the object for exclusion from overview framing. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.box"></a>

### `kit.box`

```python
def box(
    name='Box', size=(1, 1, 1), location=(0, 0, 0), material=None, rotation=(0, 0, 0), bevel=0.0,
    collection=None, ground=False
): ...
```

Return a box centered at location. Size is the full extent as a scalar or an XYZ triple. Rotation is in degrees. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.cylinder"></a>

### `kit.cylinder`

```python
def cylinder(
    name='Cylinder', radius=0.5, depth=1.0, location=(0, 0, 0), material=None, rotation=(0, 0, 0),
    segments=48, bevel=0.0, smooth=True, cap=True, collection=None, radius_top=None
): ...
```

Return a cylinder centered at location with depth along local Z. Radius_top makes a taper. Segments sets the circle resolution and cap closes the ends. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.cone"></a>

### `kit.cone`

```python
def cone(
    name='Cone', radius=0.5, depth=1.0, location=(0, 0, 0), material=None, rotation=(0, 0, 0),
    segments=48, radius_top=0.0, smooth=True, collection=None
): ...
```

Return a cone or frustum centered at location. Radius sets the base radius and radius_top sets the upper radius. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.sphere"></a>

### `kit.sphere`

```python
def sphere(
    name='Sphere', radius=0.5, location=(0, 0, 0), material=None, segments=48, rings=24, smooth=True,
    collection=None, scale=(1, 1, 1)
): ...
```

Return a UV sphere at location. Segments and rings set tessellation and scale stretches its axes. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.ico"></a>

### `kit.ico`

```python
def ico(
    name='Ico', radius=0.5, location=(0, 0, 0), material=None, subdivisions=3, smooth=False,
    collection=None
): ...
```

Return an icosphere with the requested subdivision count and radius. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.torus"></a>

### `kit.torus`

```python
def torus(
    name='Torus', radius=1.0, thickness=0.25, location=(0, 0, 0), material=None, rotation=(0, 0, 0),
    segments=64, sides=24, collection=None
): ...
```

Return a torus in the local XY plane. Radius gives the centerline radius and thickness gives the tube radius. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.plane"></a>

### `kit.plane`

```python
def plane(
    name='Plane', size=(2, 2), location=(0, 0, 0), material=None, rotation=(0, 0, 0), subdivisions=0,
    collection=None, ground=False
): ...
```

Return a plane in the local XY plane. Size gives its full extents. Subdivisions optionally create a grid. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.ground"></a>

### `kit.ground`

```python
def ground(material=None, size=400, z=0.0, name='Ground'): ...
```

Return a floor plane at height z. Studio excludes the marked floor’s extent when framing the review overview. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.lathe"></a>

### `kit.lathe`

```python
def lathe(
    name, profile, segments=64, material=None, location=(0, 0, 0), rotation=(0, 0, 0), smooth=True,
    collection=None
): ...
```

Return a mesh by revolving a sequence of (radius, Z) points around local Z. Use zero radius at a profile endpoint to close that end. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.extrude"></a>

### `kit.extrude`

```python
def extrude(
    name, polygon, height=1.0, material=None, location=(0, 0, 0), rotation=(0, 0, 0), bevel=0.0,
    collection=None
): ...
```

Return a prism from a counter-clockwise XY polygon, extruded along Z by height. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.arch_profile"></a>

### `kit.arch_profile`

```python
def arch_profile(span, rise=None, kind='gothic', steps=24): ...
```

Return the inside profile as (X, Z, center X, center Z) tuples ordered from left to right. Kind selects gothic, round, or segmental. A gothic rise near or below half the span uses the equilateral rise. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.arch"></a>

### `kit.arch`

```python
def arch(
    name='Arch', span=2.0, rise=None, kind='gothic', depth=0.5, thickness=0.3, location=(0, 0, 0),
    rotation=(0, 0, 0), material=None, pier_height=0.0, pier_width=None, collection=None, steps=24
): ...
```

Return an arch-ring mesh in the local XZ plane with depth along Y. Pier height raises the springing and adds square piers parented to the ring. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.tube"></a>

### `kit.tube`

```python
def tube(
    name, points, radius=0.05, material=None, closed=False, resolution=12, collection=None, taper=None,
    smooth=True, spline=None
): ...
```

Return a beveled curve through the control points. Use POLY for exact corners or NURBS for smooth movable points. The default is Bézier for up to 64 points and POLY above that. Fewer than two points or an unsupported spline raises `ValueError`. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.text"></a>

### `kit.text`

```python
def text(
    body, size=1.0, location=(0, 0, 0), rotation=(90, 0, 0), material=None, extrude=0.0, bevel=0.0,
    align='CENTER', font=None, name=None, collection=None, spacing=1.0
): ...
```

Return a 3D text object. Body supplies the text, spacing controls character spacing, and font selects a declared font or Blender’s default. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.font"></a>

### `kit.font`

```python
def font(source): ...
```

Load or reuse the Blender font from a declared font reference or asset. Missing or mismatched inputs follow the file helper’s errors. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.instance"></a>

### `kit.instance`

```python
def instance(obj, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, name=None, collection=None): ...
```

Return a linked object copy that shares the original data. The original collection is the default destination when available. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.array"></a>

### `kit.array`

```python
def array(obj, count, offset=(1, 0, 0), rotation_step=(0, 0, 0), name=None): ...
```

Return a list starting with the original object, followed by linked copies stepped by offset and rotation_step. A positive count sets the total number in the list. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.scatter"></a>

### `kit.scatter`

```python
def scatter(
    prototypes, count, area=(-10, 10, -10, 10), surface=None, scale=(0.8, 1.2), rotate=True,
    min_distance=0.0, seed=None, z=0.0, align_to_normal=False, collection=None, avoid=()
): ...
```

Return linked copies of the supplied prototypes using seeded positions, scale, and rotation. A surface enables placement by raycast. Minimum distance and avoid circles can reduce the count placed. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.terrain"></a>

### `kit.terrain`

```python
def terrain(
    name='Terrain', size=40.0, resolution=160, height=4.0, roughness=0.5, scale=0.08, seed=None,
    material=None, flatten_center=0.0, ridged=False, ground=True, location=(0, 0, 0)
): ...
```

Return a heightfield mesh. The noise settings shape the slopes and flatten_center levels the central area in metres. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.height_at"></a>

### `kit.height_at`

```python
def height_at(obj, x, y): ...
```

Raycast downward at world X and Y and return the hit height in world coordinates, or 0 if the ray misses. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.rock"></a>

### `kit.rock`

```python
def rock(
    name='Rock', radius=1.0, location=(0, 0, 0), material=None, seed=None, roughness=0.35, squash=0.7,
    detail=3, collection=None
): ...
```

Return a seeded, deformed icosphere. Radius, roughness, squash, and detail shape the rock. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.tree"></a>

### `kit.tree`

```python
def tree(
    name='Tree', height=6.0, location=(0, 0, 0), style='broadleaf', bark=None, leaves=None, seed=None,
    collection=None
): ...
```

Return the root empty of a seeded procedural tree. Style selects broadleaf, conifer, palm, or bare. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

## Modifiers

<a id="kit.bevel"></a>

### `kit.bevel`

```python
def bevel(obj, width=0.02, segments=3, harden=True): ...
```

Add and return a Bevel modifier. Width and segments set the edge profile, and harden controls hardened normals. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.subdivide"></a>

### `kit.subdivide`

```python
def subdivide(obj, levels=2, render_levels=None): ...
```

Add and return a Subdivision Surface modifier with viewport and optional render levels. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.displace"></a>

### `kit.displace`

```python
def displace(obj, strength=0.2, scale=1.0, kind='CLOUDS', seed=None, detail=2): ...
```

Add and return a Displace modifier with a procedural texture. Kind is a Blender texture type. Strength and scale control the displacement. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.solidify"></a>

### `kit.solidify`

```python
def solidify(obj, thickness=0.05, offset=-1.0): ...
```

Add and return a Solidify modifier. Thickness controls depth and offset controls which side it extends along. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.boolean"></a>

### `kit.boolean`

```python
def boolean(obj, cutter, operation='DIFFERENCE', hide_cutter=True): ...
```

Add and return a Boolean modifier using the cutter object. Optionally hide the cutter in the viewport and render. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.outline"></a>

### `kit.outline`

```python
def outline(obj, thickness=0.02, color='#111111'): ...
```

Add and return a Solidify modifier for an inverted-hull outline. The thickness and color apply to the outline material and hull. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

## Lights & world

<a id="kit.world"></a>

### `kit.world`

```python
def world(color='#1A1D22', strength=1.0, top=None): ...
```

Configure and return the Blender World. Supply top for a two-tone background and use strength for its lighting intensity. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.sky"></a>

### `kit.sky`

```python
def sky(
    sun_elevation=35.0, sun_rotation=0.0, strength=0.12, altitude=0.0, air=1.0, aerosol=1.0, ozone=1.0,
    sun_disc=True, sun_intensity=1.0
): ...
```

Set physical daylight and return the Sky Texture node. Sun angles are in degrees. For an exterior start at a strength of 0.08–0.2 at exposure 0. For a window-lit interior try strength 0.08 and exposure 1, then inspect the probe. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.hdri"></a>

### `kit.hdri`

```python
def hdri(source, strength=1.0, rotation=0.0, background=None, background_strength=1.0): ...
```

Set image-based world lighting and return the Environment Texture node. Rotation turns the image and an optional background color replaces it for the camera. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.sun"></a>

### `kit.sun`

```python
def sun(elevation=45.0, azimuth=30.0, strength=3.0, color='#FFF4E5', angle=1.0, name='Sun'): ...
```

Return a directional Sun light. Elevation and azimuth set direction, angle sets apparent sun size, and strength is in watts per square metre. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.area"></a>

### `kit.area`

```python
def area(
    name='Area', location=(0, -4, 4), target=(0, 0, 0), power=500.0, color='#FFFFFF', size=2.0,
    shape='RECTANGLE', size_y=None, spread=180.0
): ...
```

Return an Area light aimed at target. Size and size_y set emitter dimensions, power is in watts, and spread is in degrees. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.point"></a>

### `kit.point`

```python
def point(name='Point', location=(0, 0, 3), power=200.0, color='#FFFFFF', radius=0.1): ...
```

Return an omnidirectional Point light. Power is in watts and radius in metres. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.spot"></a>

### `kit.spot`

```python
def spot(
    name='Spot', location=(0, -4, 4), target=(0, 0, 0), power=800.0, color='#FFFFFF', angle=35.0,
    blend=0.3, radius=0.1
): ...
```

Return a Spot light aimed at target. Angle sets the beam width and blend controls edge falloff. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.three_point"></a>

### `kit.three_point`

```python
def three_point(
    target=(0, 0, 1), distance=6.0, power=800.0, warm='#FFE2C2', cool='#C9DCFF', azimuth=0.0
): ...
```

Return the (key, fill, rim) Blender light objects arranged around target. Distance sets the rig’s radius, azimuth turns it, and warm and cool set its colors. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.haze"></a>

### `kit.haze`

```python
def haze(
    density=0.02, color='#FFFFFF', anisotropy=0.3, size=(60, 60, 30), location=(0, 0, 15),
    name='Atmospheric haze'
): ...
```

Return a volume box. Density and anisotropy set scattering and size and location place the box. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

## Camera

<a id="kit.camera"></a>

### `kit.camera`

```python
def camera(
    location=(0, -10, 2), target=(0, 0, 1), lens=35.0, name='Camera', sensor=36.0, shift=(0, 0),
    clip=(0.05, 2000.0), ortho_scale=None, dof=None, fstop=4.0, active=True
): ...
```

Create and return a Blender camera. Lens and sensor are in millimetres. A target creates a tracked empty. Enable active to select this camera for the render. Depth of field accepts a focus distance or Blender object. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.target_of"></a>

### `kit.target_of`

```python
def target_of(cam): ...
```

Return the camera’s tracking target empty, or None when absent. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.dolly"></a>

### `kit.dolly`

```python
def dolly(
    cam, start, end, target_start=None, target_end=None, ease_kind='in_out', power=2.5, t0=0.0, t1=1.0
): ...
```

Return the camera after keying a straight move between start and end. Optionally animate the tracking target. The t0 and t1 values bound the move in shot progress. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.orbit"></a>

### `kit.orbit`

```python
def orbit(
    cam, center=(0, 0, 0), radius=8.0, height=2.0, start=0.0, sweep=360.0, ease_kind='linear',
    target_height=None, height_wave=0.0
): ...
```

Return the camera after keying a circular move around center. Start and sweep are degrees. A whole revolution with matching endpoint heights works in a loop. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.crane"></a>

### `kit.crane`

```python
def crane(cam, base, rise=4.0, push=2.0, ease_kind='in_out', look=None): ...
```

Return the camera after raising it from base and pushing it horizontally toward the look point. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.path"></a>

### `kit.path`

```python
def path(cam, points, targets=None, ease_kind='in_out', power=2.0, closed=False, look_ahead=0.0): ...
```

Return the camera after keying an arc-length mapped route through the points. Ease controls progress along the route. Supply target points or use look_ahead to aim down the path. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.handheld"></a>

### `kit.handheld`

```python
def handheld(cam, amount=0.6, cycles=2, seed=3): ...
```

Return the camera after adding seeded periodic rotational shake as delta rotation. Amount is in degrees. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.rack_focus"></a>

### `kit.rack_focus`

```python
def rack_focus(cam, distances, fstop=2.0): ...
```

Enable depth of field, key the supplied (time, distance in metres) values, and return Blender’s camera depth-of-field settings. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.zoom"></a>

### `kit.zoom`

```python
def zoom(cam, lens_start, lens_end, ease_kind='in_out'): ...
```

Animate lens length in millimetres and return the keyed camera data. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

## Imports

<a id="kit.import_model"></a>

### `kit.import_model`

```python
def import_model(
    source, location=(0, 0, 0), rotation=(0, 0, 0), size=None, scale=1.0, on_ground=True, name=None
): ...
```

Import a declared model and return its parent empty. Size fits the largest dimension in metres and on_ground aligns the lowest point to location Z. Unsupported formats and empty imports raise `ValueError`. [Learn](../../../docs/learn.md#references-and-assets)

<a id="kit.play_animation"></a>

### `kit.play_animation`

```python
def play_animation(root, speed=1.0, action=None, start=0.0): ...
```

Repeat the embedded action of an imported model. Speed scales its playback rate, action filters by name, and start selects shot progress. Returns the list of animated objects. Invalid speed or start or an absent matching action raises `ValueError`. [Learn](../../../docs/learn.md#references-and-assets)

<a id="kit.blend_material"></a>

### `kit.blend_material`

```python
def blend_material(source): ...
```

Append and return the first material in a declared Blender asset. Raises `ValueError` if the file has no materials. [Learn](../../../docs/learn.md#references-and-assets)

<a id="kit.image_plane"></a>

### `kit.image_plane`

```python
def image_plane(
    source, height=2.0, location=(0, 0, 1), rotation=(90, 0, 0), index=0, emission=0.0, name=None
): ...
```

Return a plane scaled to the image aspect ratio and requested height. Index selects the video frame or asset file. [Learn](../../../docs/learn.md#references-and-assets)

<a id="kit.data"></a>

### `kit.data`

```python
def data(source): ...
```

Return the decoded JSON value or a list of CSV or TSV row dictionaries with numeric cells converted. A missing or mismatched reference raises `ValueError`. [Learn](../../../docs/learn.md#references-and-assets)

<a id="kit.read_text"></a>

### `kit.read_text`

```python
def read_text(source): ...
```

Return the UTF-8 text from a declared shot list or notes reference. [Learn](../../../docs/learn.md#references-and-assets)

<a id="kit.svg"></a>

### `kit.svg`

```python
def svg(source, size=2.0, extrude=0.02, material=None, location=(0, 0, 0), rotation=(90, 0, 0)): ...
```

Import filled SVG curves and return their parent empty, scaled to the requested width in metres. Empty filled geometry or nonpositive width raises `ValueError`. [Learn](../../../docs/learn.md#references-and-assets)

<a id="kit.references_by_role"></a>

### `kit.references_by_role`

```python
def references_by_role(role): ...
```

Return the list of attached Reference objects that match the exact role. [Learn](../../../docs/learn.md#references-and-assets)

## Figures

<a id="kit.figure"></a>

### `kit.figure`

```python
def figure(
    name='Figure', height=1.75, location=(0, 0, 0), material=None, head_material=None, build=1.0,
    facing=0.0
): ...
```

Return a dictionary of named joint empties for a stylized mannequin, including root, hips, chest, neck, head, shoulders, elbows, hips, and knees. Height is in metres and facing is in degrees. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.walk"></a>

### `kit.walk`

```python
def walk(J, cycles=2, stride=30.0, arm_swing=25.0, bounce=0.03, travel=None): ...
```

Key a walk on the supplied joint dictionary and return it. Cycles sets the step rhythm. Supply travel as (start, end) to move the root across the shot. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.idle"></a>

### `kit.idle`

```python
def idle(J, cycles=1, breathe=0.015, sway=2.0): ...
```

Key periodic breathing and weight shift on the joint dictionary and return it. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.wave_hand"></a>

### `kit.wave_hand`

```python
def wave_hand(J, side='r', cycles=3, start=0.0, end=1.0): ...
```

Return the joint dictionary after keying a raised arm and waving elbow. Use side l or r and normalized start and end. [Learn](../../../docs/learn.md#time-and-motion)

## Physics

<a id="kit.particles"></a>

### `kit.particles`

```python
def particles(
    emitter, count=500, lifetime=None, velocity=2.0, random_velocity=0.5, gravity=1.0, instance=None,
    size=0.05, size_random=0.3, start=0.0, end=0.7, seed=None, physics='NEWTON', render_emitter=False
): ...
```

Add and return a Blender particle system. Lifetime is in frames and emission start and end are normalized. A scalar velocity follows surface normals. A vector uses emitter axes. Instance makes each particle render as an object. [Learn](../../../docs/learn.md#time-and-motion)

<a id="kit.rigid_body"></a>

### `kit.rigid_body`

```python
def rigid_body(obj, kind='ACTIVE', mass=1.0, shape='CONVEX_HULL', friction=0.5, bounce=0.2): ...
```

Add and return the Blender rigid body settings on the object. The runner bakes enabled caches into the scene. Use PASSIVE for a static collider. Shape, mass, friction, and bounce control the simulation. [Learn](../../../docs/learn.md#time-and-motion)

## Render

<a id="kit.glow"></a>

### `kit.glow`

```python
def glow(strength=0.35, size=0.25, threshold=1.0): ...
```

Create a compositor and return its fog-glow Glare node. Raises `ValueError` if the scene already has a compositor graph. [Learn](../../../docs/learn.md#render-stages)

<a id="kit.render"></a>

### `kit.render`

```python
def render(
    engine=None, motion_blur=None, shutter=None, exposure=None, look=None, bounces=None,
    transparent=None, film_filter=None, view_transform=None, gamma=None, freestyle=None,
    line_thickness=1.5, line_color='#111111', volume_step=None
): ...
```

Apply render overrides and return the Blender scene. Engine accepts Cycles or EEVEE, and look and view_transform select color management. Studio selects sample counts for each stage. [Learn](../../../docs/learn.md#render-stages)

Set film transparency in the [brief](operations.md#brief). An explicit `transparent` argument that disagrees with the brief fails the probe.

## Utilities

<a id="kit.bounds"></a>

### `kit.bounds`

```python
def bounds(objects): ...
```

Return lower and upper world-space corners as two Blender Vectors based on evaluated geometry. Returns two zero vectors when no supported geometry is present. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)

<a id="kit.note"></a>

### `kit.note`

```python
def note(text): ...
```

Write text to the render stage log with a KIT_NOTE prefix. Returns None. [Learn](../../../docs/learn.md#scene-scripts-and-the-scene-kit)
