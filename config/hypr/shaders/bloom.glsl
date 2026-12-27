#version 300 es
// ryu-shader :: bloom — soft highlight glow with highlight roll-off (static, 12-tap blur)
precision highp float;
in vec2 v_texcoord;
uniform sampler2D tex;
layout(location = 0) out vec4 fragColor;

const vec2 TAPS[12] = vec2[12](
    vec2( 1.0,  0.0), vec2(-1.0,  0.0), vec2( 0.0,  1.0), vec2( 0.0, -1.0),
    vec2( 0.7071,  0.7071), vec2(-0.7071,  0.7071), vec2( 0.7071, -0.7071), vec2(-0.7071, -0.7071),
    vec2( 1.8,  0.9), vec2(-1.8,  0.9), vec2( 0.9, -1.8), vec2(-0.9, -1.8)
);

void main() {
    vec2 px = 1.0 / vec2(textureSize(tex, 0));
    vec3 base = texture(tex, v_texcoord).rgb;

    // wide, soft glow from the bright parts of the frame
    vec3 glow = vec3(0.0);
    for (int i = 0; i < 12; i++) {
        vec2 uv = clamp(v_texcoord + TAPS[i] * px * 9.0, 0.0, 1.0);
        vec3 s = texture(tex, uv).rgb;
        glow += max(s - 0.42, 0.0);
    }
    glow /= 12.0;

    // tighter halo for small bright details (cursor, text, icons)
    vec3 tight = vec3(0.0);
    for (int i = 0; i < 8; i++) {
        vec2 uv = clamp(v_texcoord + TAPS[i] * px * 3.0, 0.0, 1.0);
        tight += max(texture(tex, uv).rgb - 0.55, 0.0);
    }
    tight /= 8.0;

    vec3 col = base + glow * 1.45 + tight * 0.55;

    // soft highlight roll-off and a touch of desaturation in the bloom
    col = col / (1.0 + max(col - 0.86, 0.0) * 0.70);
    float luma = dot(col, vec3(0.2126, 0.7152, 0.0722));
    col = mix(vec3(luma), col, 0.90);

    // very light vignette so the glow feels lens-like
    vec2 q = v_texcoord - 0.5;
    col *= 1.0 - smoothstep(0.34, 0.90, dot(q, q)) * 0.22;

    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
