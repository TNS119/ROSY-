import re
from pathlib import Path

widget_file = Path("frontend/widget.html")
c = widget_file.read_text(encoding="utf-8")

# 1. Remove fogCanvas HTML element
old_fog_canvas = """    <!-- Atmospheric Volumetric Fog Canvas (Layered behind 3D Rose) -->
    <canvas id="fogCanvas" class="absolute inset-0 w-full h-full pointer-events-none z-0"></canvas>"""
assert old_fog_canvas in c, "old_fog_canvas not found"
c = c.replace(old_fog_canvas, "")

# 2. Update state defaults
old_state = """        autoRotate: false, // User requested: do NOT revolve
        transparentBg: 1.0,
        camYaw: 0.0, // Directly facing the user
        camPitch: 0.22, // Exact reference pitch angle
        camDist: 3.90 // Generous distance so the entire rose fits with 100% zero clipping"""

new_state = """        autoRotate: false, // User requested: do NOT revolve
        transparentBg: 1.0,
        camYaw: 0.0, // Directly facing the user
        camPitch: 0.08, // Exact reference pitch angle for head-on focus
        camDist: 3.50 // Exact centered distance with zero clipping"""

assert old_state in c, "old_state not found"
c = c.replace(old_state, new_state)

# 3. Update sdRosyCore: pure reference centering (zero z-offset), sharp bevel
old_core = """// 3D Elevated & Embossed ROSY Core Text (Flat, crisp, zero cardboard dot)
float sdRosyCore(vec3 pWorld) {
  vec3 p = getFloatPos(pWorld);
  // Elevate the ROSY name prominently (+z by 0.05) towards the top surface
  vec3 q = (p - vec3(0.0, 0.0, 0.05)) / uEtchScale;

  vec2 halfDim = vec2(0.64, 0.24);
  vec2 uv = q.xy / (halfDim * 2.0) + 0.5;
  vec2 clampedUv = clamp(uv, 0.002, 0.998);
  float d2d = texture(uRosySDF, clampedUv).r;

  vec2 outside = max(abs(q.xy) - halfDim, 0.0);
  float dRect = d2d + length(outside);

  float dSlab = abs(q.z) - (uEtchDepth / uEtchScale);
  float dCore = opSmoothIntersection(dRect, dSlab, 0.022);
  return dCore * uEtchScale;
}"""

new_core = """// 3D Elevated & Embossed ROSY Core Text (Flat, crisp, zero cardboard dot, zero distortion)
float sdRosyCore(vec3 pWorld) {
  vec3 p = getFloatPos(pWorld);
  vec3 q = p / uEtchScale;

  vec2 halfDim = vec2(0.64, 0.24);
  vec2 uv = q.xy / (halfDim * 2.0) + 0.5;
  vec2 clampedUv = clamp(uv, 0.002, 0.998);
  float d2d = texture(uRosySDF, clampedUv).r;

  vec2 outside = max(abs(q.xy) - halfDim, 0.0);
  float dRect = d2d + length(outside);

  float dSlab = abs(q.z) - (uEtchDepth / uEtchScale);
  float dCore = opSmoothIntersection(dRect, dSlab, 0.015);
  return dCore * uEtchScale;
}"""

assert old_core in c, "old_core not found"
c = c.replace(old_core, new_core)

# 4. Update inHit == 3 in traceInterior for razor-sharp white frosted letters
old_interior_hit3 = """      float tCore = traceExitCore(pIn, curRd);

      vec3 coreBase = mix(activeTint * 0.35 + 0.65, vec3(0.96, 0.99, 1.0), uCoreFrost);
      vec3 coreLit = coreBase * (0.38 + 0.85 * ndl * uLightInt) * uLightColor;
      coreLit += mix(activeTint, vec3(1.0), 0.55) * rim * (0.55 + 0.75 * uCoreFrost);
      coreLit += uLightColor * uLightInt * cSpec * 0.5;

      float opacity = clamp(mix(0.32, 0.96, uCoreFrost) + tCore * 0.9, 0.0, 0.98);
      accum += throughput * coreLit * opacity;"""

new_interior_hit3 = """      float tCore = traceExitCore(pIn, curRd);

      // Razor-sharp frosted white core text with brilliant specular highlights
      vec3 coreBase = vec3(0.98, 0.99, 1.0);
      vec3 coreLit = coreBase * (0.60 + 0.85 * ndl * uLightInt) * uLightColor;
      coreLit += vec3(1.0) * rim * 0.85;
      coreLit += uLightColor * uLightInt * cSpec * 0.95;

      float opacity = clamp(0.92 + tCore * 1.5, 0.0, 0.99);
      accum += throughput * coreLit * opacity;"""

assert old_interior_hit3 in c, "old_interior_hit3 not found"
c = c.replace(old_interior_hit3, new_interior_hit3)

# 5. Guaranteed pure zero alpha on missing rays (t < 0.0)
old_main_t_check = """  if (t < 0.0) {
    if (uTransparentBg > 0.5) {
      alpha = 0.0;
    } else {
      col = sampleEnv(rd);
    }
  }"""

new_main_t_check = """  if (t < 0.0) {
    if (uTransparentBg > 0.5) {
      fragColor = vec4(0.0);
      return;
    } else {
      col = sampleEnv(rd);
    }
  }"""

assert old_main_t_check in c, "old_main_t_check not found"
c = c.replace(old_main_t_check, new_main_t_check)

# 6. Update createRosySDFTexture font & letterSpacing
old_sdf_tex = """        if ('letterSpacing' in ctx) ctx.letterSpacing = '14px';
        ctx.font = '900 102px "Arial Black", "Helvetica Neue", Arial, sans-serif';
        ctx.fillText(label, SDF_W * 0.5, SDF_H * 0.52);"""

new_sdf_tex = """        if ('letterSpacing' in ctx) {
          ctx.letterSpacing = '8px';
        }
        let fontSize = 116;
        do {
          ctx.font = `900 ${fontSize}px "Arial Black", "Impact", "Helvetica Neue", Arial, sans-serif`;
          fontSize -= 4;
        } while (ctx.measureText(label).width > SDF_W * 0.88 && fontSize > 32);

        ctx.fillText(label, SDF_W * 0.5, SDF_H * 0.52);"""

assert old_sdf_tex in c, "old_sdf_tex not found"
c = c.replace(old_sdf_tex, new_sdf_tex)

# 7. Remove fog engine functions and variables
fog_block_regex = r"// Atmospheric Volumetric Fog & Acoustic Shockwave Engine.*?fctx\.restore\(\);\s*\}"
m = re.search(fog_block_regex, c, re.DOTALL)
assert m, "fog_block_regex not found"
c = c[:m.start()] + "// Volumetric Fog removed per user requirement (pure 100% transparent background)" + c[m.end():]

# 8. Remove renderFog call in renderFrame
old_render_fog = """        // Render Layer 1: Atmospheric Volumetric Fog Bed & Acoustic Shockwaves
        renderFog(now, rms, isVoiceActive);"""
assert old_render_fog in c, "old_render_fog not found"
c = c.replace(old_render_fog, "")

# 9. Remove fogCanvas resize
old_fog_resize = """        if (fogCanvas && (fogCanvas.width !== w || fogCanvas.height !== h)) {
          fogCanvas.width = w;
          fogCanvas.height = h;
        }"""
assert old_fog_resize in c, "old_fog_resize not found"
c = c.replace(old_fog_resize, "")

# 10. Update target and setScale
old_target = "const target = [0.0, -0.02, 0.0];"
new_target = "const target = [0.0, 0.0, 0.0];"
assert old_target in c, "old_target not found"
c = c.replace(old_target, new_target)

old_scale_dist = "state.camDist = 3.90 * (420 / Math.max(280, scaleVal));"
new_scale_dist = "state.camDist = 3.50 * (420 / Math.max(280, scaleVal));"
assert old_scale_dist in c, "old_scale_dist not found"
c = c.replace(old_scale_dist, new_scale_dist)

widget_file.write_text(c, encoding="utf-8")
print("SUCCESS: Successfully applied all updates to frontend/widget.html!")
