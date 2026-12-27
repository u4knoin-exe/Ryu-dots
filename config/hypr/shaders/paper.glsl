#version 300 es
// ryu-shader :: paper — e-ink style dithered monochrome (static, no time uniform)
precision highp float;
in vec2 v_texcoord;
uniform sampler2D tex;
layout(location = 0) out vec4 fragColor;

const float BAYER[16] = float[16](
    0.0,  8.0,  2.0, 10.0,
   12.0,  4.0, 14.0,  6.0,
    3.0, 11.0,  1.0,  9.0,
   15.0,  7.0, 13.0,  5.0
);

void main() {
    vec3 src = texture(tex, v_texcoord).rgb;
    float luma = dot(src, vec3(0.299, 0.587, 0.114));
    luma = smoothstep(0.015, 0.985, luma);

    ivec2 cell = ivec2(mod(floor(gl_FragCoord.xy), 4.0));
    float threshold = (BAYER[cell.x + cell.y * 4] + 0.5) / 16.0;

    // 4-level ink quantisation with ordered dithering, then a little of the smooth tone back
    float levels = 4.0;
    float ink = floor(luma * (levels - 1.0) + threshold) / (levels - 1.0);
    ink = mix(ink, luma, 0.22);

    // ink on slightly warm paper: lifted blacks, softened whites, tiny paper grain
    vec3 paper = vec3(0.960, 0.948, 0.925);
    vec3 carbon = vec3(0.050, 0.048, 0.045);
    vec3 col = mix(paper, carbon, ink);
    col *= 0.985 + 0.015 * fract(sin(dot(floor(gl_FragCoord.xy), vec2(12.9898, 78.233))) * 43758.5453);

    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
