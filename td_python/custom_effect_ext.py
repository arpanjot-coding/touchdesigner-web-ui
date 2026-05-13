"""
TouchDesigner Web UI - Custom Effect Transition Extension
=======================================================
Generates and manages the internal nodes for custom transition effects.
"""

class CustomEffectExt:
    def __init__(self, ownerComp):
        self.comp = ownerComp
        print("[Custom Effect] Initializing...")
        run("args[0].Build()", self, delayFrames=15, delayRef=ownerComp)

    def Build(self):
        """Builds the internal node network for custom transitions."""
        comp = self.comp

        # 1. Select the current page TOP
        sel_cur = comp.op('select_current') or comp.create(selectTOP, 'select_current')
        sel_cur.nodeX = 0; sel_cur.nodeY = 0
        sel_cur.par.top = '../transition_0/in_current'

        # 2. Select the next page TOP
        sel_nxt = comp.op('select_next') or comp.create(selectTOP, 'select_next')
        sel_nxt.nodeX = 0; sel_nxt.nodeY = -150
        sel_nxt.par.top = '../transition_0/in_next'

        # 3. Select the transition fraction CHOP
        sel_frac = comp.op('select_fraction') or comp.create(selectCHOP, 'select_fraction')
        sel_frac.nodeX = 600; sel_frac.nodeY = 150
        sel_frac.par.chop = '../transition_0/timer1'

        # --- Effect 1: Iris Wipe ---
        circle = comp.op('circle_mask') or comp.create(circleTOP, 'circle_mask')
        circle.nodeX = 0; circle.nodeY = -300
        circle.par.radius1.expr = "(op('select_fraction')[0] * 1.5) if op('select_fraction') and op('select_fraction').numChans > 0 else 0"
        circle.par.radius2.expr = "(op('select_fraction')[0] * 1.5) if op('select_fraction') and op('select_fraction').numChans > 0 else 0"
        circle.par.softness = 0.1
        circle.par.resolutionw.expr = "op('select_current').width or 1920"
        circle.par.resolutionh.expr = "op('select_current').height or 1080"

        matte = comp.op('iris_wipe') or comp.create(matteTOP, 'iris_wipe')
        matte.nodeX = 200; matte.nodeY = -300
        try: matte.inputConnectors[0].connect(sel_nxt)
        except: pass
        try: matte.inputConnectors[1].connect(sel_cur)
        except: pass
        try: matte.inputConnectors[2].connect(circle)
        except: pass

        # --- Effect 2: Pixelate Dissolve ---
        res1 = comp.op('pixelate_cur') or comp.create(resolutionTOP, 'pixelate_cur')
        res1.nodeX = 200; res1.nodeY = 0
        res1.par.outputresolution = 9 # Custom Resolution
        res1.par.resolutionw.expr = "max(10, 1920 * (1.0 - (op('select_fraction')[0] if op('select_fraction') and op('select_fraction').numChans > 0 else 0)))"
        res1.par.resolutionh.expr = "max(10, 1080 * (1.0 - (op('select_fraction')[0] if op('select_fraction') and op('select_fraction').numChans > 0 else 0)))"
        try: res1.inputConnectors[0].connect(sel_cur)
        except: pass

        res2 = comp.op('pixelate_nxt') or comp.create(resolutionTOP, 'pixelate_nxt')
        res2.nodeX = 200; res2.nodeY = -150
        res2.par.outputresolution = 9 # Custom Resolution
        res2.par.resolutionw.expr = "max(10, 1920 * (op('select_fraction')[0] if op('select_fraction') and op('select_fraction').numChans > 0 else 0))"
        res2.par.resolutionh.expr = "max(10, 1080 * (op('select_fraction')[0] if op('select_fraction') and op('select_fraction').numChans > 0 else 0))"
        try: res2.inputConnectors[0].connect(sel_nxt)
        except: pass

        cross = comp.op('crossfade_pixelate') or comp.create(crossTOP, 'crossfade_pixelate')
        cross.nodeX = 400; cross.nodeY = -150
        cross.par.cross.expr = "op('select_fraction')[0] if op('select_fraction') and op('select_fraction').numChans > 0 else 0"
        try: cross.inputConnectors[0].connect(res1)
        except: pass
        try: cross.inputConnectors[1].connect(res2)
        except: pass

        # --- Switch between effects ---
        effect_switch = comp.op('choose_effect') or comp.create(switchTOP, 'choose_effect')
        effect_switch.nodeX = 600; effect_switch.nodeY = -150
        try: effect_switch.inputConnectors[0].connect(matte)
        except: pass
        try: effect_switch.inputConnectors[1].connect(cross)
        except: pass

        out1 = comp.op('out1') or comp.create(outTOP, 'out1')
        out1.nodeX = 800; out1.nodeY = -150
        try: out1.inputConnectors[0].connect(effect_switch)
        except: pass

        # Ensure custom parameter expression is set
        try:
            effect_switch.par.index.expr = "me.parent().par.Effect.menuIndex"
        except:
            pass

        # Align script DAT
        ext_dat = comp.op('custom_effect_ext')
        if ext_dat:
            ext_dat.nodeX = 0; ext_dat.nodeY = 150

        print("[Custom Effect] Internal network built.")
