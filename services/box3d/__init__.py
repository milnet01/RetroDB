"""A game's 3D box built from its scans (PASS-59-326); the face builders are
ported from Slipcase. Entry point: build.build_for_game."""

# Height a box's front picture is stored at, in px (PASS-59-326 §4.1): the
# faces are drawn no larger. services/box_faces.py calls it TARGET_HEIGHT.
FACE_HEIGHT = 1080
