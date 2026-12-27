#version 300 es
// ryu-shader :: crt — gentle barrel curve, scanlines, chromatic fringes and vignette (static)
precision highp float;
in vec2 v_texcoord;
uniform sampler2D tex;
layout(location = 0) out vec4 fragColor;

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

void main() {
    vec2 c = v_texcoord - 0.5;
    float r2 = dot(c, c);

    // slight CRT bulge: the corners pull in a few pixels
    vec2 uv = 0.5 + c * (1.0 + 0.045 * r2);
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    // chromatic aberration grows softly toward the edges
    vec2 dir = c * (0.0012 + 0.0032 * r2);
    vec3 col;
    col.r = texture(tex, uv + dir).r;
    col.g = texture(tex, uv).g;
    col.b = texture(tex, uv - dir).b;

    // scanlines every other physical pixel + faint aperture grille on green
    float scan = 0.90 + 0.10 * sin(gl_FragCoord.y * 3.14159265);
    float grille = 0.985 + 0.015 * sin(gl_FragCoord.x * 2.0943951);
    col *= scan * grille;

    // phosphor glow: blend in a small bright neighbourhood
    vec2 px = 1.0 / vec2(textureSize(tex, 0));
    vec3 blur = texture(tex, clamp(uv + vec2(px.x, 0.0) * 2.0, 0.0, 1.0)).rgb
              + texture(tex, clamp(uv - vec2(px.x, 0.0) * 2.0, 0.0, 1.0)).rgb
              + texture(tex, clamp(uv + vec2(0.0, px.y) * 2.0, 0.0, 1.0)).rgb
              + texture(tex, clamp(uv - vec2(0.0, px.y) * 2.0, 0.0, 1.0)).rgb;
    blur *= 0.25;
    col = mix(col, max(col, blur * 1.08), 0.22);

    // vignette + static noise
    col *= 1.0 - smoothstep(0.28, 0.80, r2) * 0.50;
    col += (hash(gl_FragCoord.xy) - 0.5) * 0.028;

    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
