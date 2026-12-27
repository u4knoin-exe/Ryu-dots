#version 300 es
// ryu-shader :: grain — static film grain, contrast lift and vignette (no time uniform)
precision highp float;
in vec2 v_texcoord;
uniform sampler2D tex;
layout(location = 0) out vec4 fragColor;

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453123);
}

void main() {
    vec3 col = texture(tex, v_texcoord).rgb;

    // gentle desaturation, filmic contrast and a soft shoulder on highlights
    float luma = dot(col, vec3(0.2126, 0.7152, 0.0722));
    col = mix(vec3(luma), col, 0.84);
    col = (col - 0.5) * 1.07 + 0.5;
    col = col / (1.0 + max(col - 0.82, 0.0) * 0.55);

    // two layers of static grain: fine per-pixel + coarser clumps
    float fine = hash(gl_FragCoord.xy) - 0.5;
    float coarse = hash(floor(gl_FragCoord.xy * 0.5) + 19.0) - 0.5;
    float chroma = hash(floor(gl_FragCoord.xy) + 71.0) - 0.5;
    col += vec3(fine * 0.040 + coarse * 0.032) + vec3(chroma * 0.010, -chroma * 0.006, chroma * 0.012);

    // vignette pulls the eye to the centre
    vec2 q = v_texcoord - 0.5;
    col *= 1.0 - smoothstep(0.30, 0.86, dot(q, q)) * 0.38;

    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
