{
  "$schema": "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json",
  "logo": {
    "type": "kitty",
    "source": "{{home}}/.cache/ryu/waifu/current.png",
    "width": 22,
    "height": 11,
    "preserveAspectRatio": true,
    "padding": {
      "top": 1,
      "left": 2,
      "right": 5
    }
  },
  "display": {
    "separator": "  ",
    "key": {
      "width": 9,
      "paddingLeft": 0
    },
    "color": {
      "keys": "38;2;{{muted_rgb}}",
      "title": "1;38;2;{{accent_rgb}}",
      "output": "38;2;{{fg_rgb}}",
      "separator": "38;2;{{muted_rgb}}"
    }
  },
  "modules": [
    {
      "type": "title",
      "format": "{user-name}@{host-name}"
    },
    {
      "type": "custom",
      "format": " \u001b[38;2;{{accent_rgb}}m──\u001b[38;2;{{muted_rgb}}m──────────────────────────\u001b[0m"
    },
    {
      "type": "os",
      "key": "os",
      "keyWidth": 9
    },
    {
      "type": "kernel",
      "key": "kernel",
      "keyWidth": 9
    },
    {
      "type": "wm",
      "key": "wm",
      "keyWidth": 9
    },
    {
      "type": "shell",
      "key": "shell",
      "keyWidth": 9
    },
    {
      "type": "terminal",
      "key": "term",
      "keyWidth": 9
    },
    {
      "type": "cpu",
      "key": "cpu",
      "keyWidth": 9
    },
    {
      "type": "memory",
      "key": "memory",
      "keyWidth": 9
    },
    {
      "type": "disk",
      "key": "disk",
      "keyWidth": 9,
      "folders": "/"
    },
    {
      "type": "uptime",
      "key": "uptime",
      "keyWidth": 9
    },
    {
      "type": "colors",
      "symbol": "circle",
      "paddingLeft": 1
    }
  ]
}
