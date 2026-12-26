# Echoes of Wisdom 1.1.0. The camera chooses the default aspect only if bit 4 of its override mask is clear.
# Keep the selection, vertical FOV and render targets. The Mac presenter displays the resulting anamorphic frame
# at the same aspect the camera used. See README.md for the traces and the ReTri reference.
import ultrawide as wide
from nso_asm import ADRP, B, BEQ


def ultrawide(ctx):
    here, emit = ctx.here, ctx.emit

    ctx.ultrawide_width = 1920
    wide.literal(ctx, 0x348084, 9, wide.ASPECT)

    # Projected markers: each function maps clip x to (0.5 + 0.5*x/w)*1920 - 960 before rounding to
    # layout units. Use the matching wider span and origin so the reticle stays over its world position.
    for width, origin in ((0x24e35ec, 0x24e3670), (0x24ff390, 0x24ff410), (0x24ff660, 0x24ff6e0),
                          (0x251bc58, 0x251bcd4), (0x259bce4, 0x259bd68), (0x2639f10, 0x2639f94),
                          (0x263ad94, 0x263ae18)):
        wide.literal(ctx, width, 8, wide.WIDTH)
        wide.literal(ctx, origin, 8, wide.LEFT)

    # Ui2d panes copy the projection. Text has already multiplied it by the glyph transform, so check the
    # input at x2 instead. Scale the entire first row (including translations) only for the 1920-wide
    # projection. The minimap's 300-wide offscreen layout must keep its own coordinates. Both sites are
    # leaf functions with w8, w9, v4 and flags dead here. The next store writes rows 2 and 3 unchanged.
    for at, read, name in ((0x50b78, 0x1e260008, 'pane'), (0x868e0, 0xb9400048, 'text')):
        ctx.site(at, '200400ad')
        start = here()
        emit(read)         # fmov w8,s0 (pane) or ldr w8,[x2] (text)
        emit(0x52911129)   # mov w9,#0x8889
        emit(0x72a75109)   # movk w9,#0x3a88,lsl #16 (2/1920)
        emit(0x6b09011f)   # cmp w8,w9
        emit(0x54000081)   # b.ne store
        emit(ADRP(8, here(), ctx.state))
        emit(0xbd400104 | (wide.SCALE_X // 4) << 10)   # ldr s4,[x8,#SCALE_X]
        emit(0x4f849000)   # fmul v0.4s,v0.4s,v4.s[0]
        emit(0xad000420)   # store: stp q0,q1,[x1]
        emit(B(here(), at + 4))
        ctx.put(at, [B(at, start)], f'Ui2d {name}: preserve screen layout proportions')

    # Ui2d sets the pane rectangle *after* copying the projection. Two paths finish the 560-byte
    # uniform here, then advance x1 to the transform and tail-call 0x50b84. Only a full centered
    # background on the screen pass should cover the display. Uniform zoom keeps its proportions
    # and trims the top and bottom. Logo, prompt, text, buttons and offscreen maps are separate.
    for at in (0x505a0, 0x50784):
        ctx.site(at, '21000191')
        start = here()
        done = start + 22 * 4
        emit(0xf9410828)   # ldr x8,[x1,#0x210] (width, height)
        emit(0xd2a89e09)   # mov x9,#0x44f00000 (1920)
        emit(0xf2e890e9)   # movk x9,#0x4487,lsl #48 (1080)
        emit(0xeb09011f)   # cmp x8,x9
        emit(BEQ(here(), done) | 1)  # b.ne
        emit(0xf9410c28)   # ldr x8,[x1,#0x218] (left, top)
        emit(0xd2b88e09)   # mov x9,#0xc4700000 (-960)
        emit(0xf2e880e9)   # movk x9,#0x4407,lsl #48 (540)
        emit(0xeb09011f)
        emit(BEQ(here(), done) | 1)
        emit(0xb9401428)   # ldr w8,[x1,#0x14] (projection Y)
        emit(0x52973ac9)   # mov w9,#0xb9d6
        emit(0x72a75e49)   # movk w9,#0x3af2,lsl #16 (2/1080)
        emit(0x6b09011f)   # cmp w8,w9
        emit(BEQ(here(), done) | 1)
        emit(ADRP(8, here(), ctx.state))
        emit(0xbd400104 | (wide.SCALE_X // 4) << 10)
        emit(0x4e040484)   # dup v4.4s,v4.s[0]
        emit(0xad400420)   # ldp q0,q1,[x1]
        emit(0x6e24fc00)   # fdiv v0.4s,v0.4s,v4.4s
        emit(0x6e24fc21)   # fdiv v1.4s,v1.4s,v4.4s
        emit(0xad000420)   # stp q0,q1,[x1]
        emit(0x91010021)   # done: add x1,x1,#0x40
        emit(B(here(), at + 4))
        ctx.put(at, [B(at, start)], 'Ui2d: fill the display with centered full-screen backgrounds')


build = '9f221e1afa65ba5443e955158ab97da8'
STUBS = {build: ultrawide}
CAPABILITIES = {build: ('ULTRAWIDE',)}

BINDING = [
    {'what': 'ultrawide camera, Ui2d and projected markers', 'now': 'build', 'goal': 'game', 'purpose': 'rendering',
     'why': 'the game supplies its own camera aspect and screen-space conversions, independent of the VI layer size',
     'blocked': 'only one main verified, and 21 sites construct the same 16:9 literal. A match must distinguish the gameplay camera and all layout conversions'},
]
