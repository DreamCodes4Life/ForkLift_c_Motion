import math
import omni
import omni.usd
from pxr import UsdGeom, Gf

# ---------------------------
# CONFIG
# ---------------------------
FORKLIFT_PATH = "/World/forklift_c"
segment_length = 50.0
speed = 1.0
turn_duration = 2.0

# ---------------------------
# LOAD PRIM
# ---------------------------
stage = omni.usd.get_context().get_stage()
prim = stage.GetPrimAtPath(FORKLIFT_PATH)

if not prim.IsValid():
    raise RuntimeError("Forklift prim not found at /World/forklift_c")

xform = UsdGeom.Xformable(prim)

# Initial transform
init_pos = Gf.Vec3d(0, 0, 0)
init_orient = Gf.Quatd(1, 0, 0, 0)

for op in xform.GetOrderedXformOps():
    if op.GetOpType() == UsdGeom.XformOp.TypeTranslate:
        val = op.Get()
        if val:
            init_pos = Gf.Vec3d(*val)
    elif op.GetOpType() == UsdGeom.XformOp.TypeOrient:
        val = op.Get()
        if val:
            init_orient = Gf.Quatd(val.GetReal(), val.GetImaginary())

# Ensure xform ops exist
translate_op = None
orient_op = None

for op in xform.GetOrderedXformOps():
    if op.GetOpType() == UsdGeom.XformOp.TypeTranslate:
        translate_op = op
    elif op.GetOpType() == UsdGeom.XformOp.TypeOrient:
        orient_op = op

if translate_op is None:
    translate_op = xform.AddTranslateOp()

if orient_op is None:
    orient_op = xform.AddOrientOp()

# ---------------------------
# MOTION VARIABLES
# ---------------------------
t = 0.0
t_segment = segment_length / speed
t_turn_start = t_segment
t_turn_end = t_segment + turn_duration
t_total = (2 * t_segment) + turn_duration
base_yaw = 0.0

def yaw_to_quat(y):
    h = y * 0.5
    return Gf.Quatd(math.cos(h), Gf.Vec3d(0, 0, math.sin(h)))

app = omni.kit.app.get_app()
sub = None

# ---------------------------
# UPDATE CALLBACK
# ---------------------------
def on_update(event):
    global t, sub

    payload = getattr(event, "payload", {})
    dt = float(payload.get("dt", 1.0 / 60.0))

    t += dt
    if t > t_total:
        t = t_total

    # Motion phases
    if t <= t_segment:
        s = t * speed
        pos = init_pos + Gf.Vec3d(s, 0, 0)
        yaw = base_yaw

    elif t <= t_turn_end:
        pos = init_pos + Gf.Vec3d(segment_length, 0, 0)
        tau = (t - t_turn_start) / (turn_duration)
        yaw = base_yaw + tau * (math.pi * 0.5)

    else:
        time2 = t - t_turn_end
        s2 = min(time2 * speed, segment_length)
        pos = init_pos + Gf.Vec3d(segment_length, s2, 0)
        yaw = base_yaw + (math.pi * 0.5)

    # Apply transforms
    orient = yaw_to_quat(yaw) * init_orient
    translate_op.Set(pos)
    orient_op.Set(orient)

    if t >= t_total:
        print("Forklift motion complete.")
        if sub:
            sub.unsubscribe()
            sub = None

# ---------------------------
# START MOTION
# ---------------------------
sub = app.get_update_event_stream().create_subscription_to_pop(
    on_update, name="forklift_motion"
)

print("Forklift motion started.")

# Stop helper
def stop_motion():
    global sub
    if sub:
        sub.unsubscribe()
        sub = None
        print("Motion stopped.")
