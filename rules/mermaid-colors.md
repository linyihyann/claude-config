# Mermaid 圖要指定顏色

產出 Mermaid 圖（流程圖、時序圖）時，一律指定顏色，不用預覽的預設主題。深色預覽的預設主題是灰黑色方框配灰色箭頭，顏色太接近，看不清楚：

- 方框用淺色底、深色字，不用灰黑色底
- 箭頭用和背景、方框都明顯不同的顏色，淺色與深色預覽都要看得清楚
- 箭頭上的文字用白底深色字

流程圖在 `flowchart` 前一行加：

```
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#c7d9f0', 'primaryTextColor': '#111827', 'primaryBorderColor': '#4b6a96', 'lineColor': '#2563eb', 'textColor': '#111827', 'edgeLabelBackground': '#ffffff'}}}%%
```

時序圖在 `sequenceDiagram` 前一行加下面這行，並把所有訊息包在 `rect rgb(241, 245, 249)` … `end` 裡，讓箭頭畫在淺色底上：

```
%%{init: {'themeVariables': {'noteBkgColor': '#c7d9f0', 'noteTextColor': '#111827', 'noteBorderColor': '#4b6a96', 'actorBkg': '#c7d9f0', 'actorBorder': '#4b6a96', 'actorTextColor': '#111827', 'actorLineColor': '#4b6a96', 'signalColor': '#111827', 'signalTextColor': '#111827', 'labelTextColor': '#111827', 'labelBoxBkgColor': '#c7d9f0', 'labelBoxBorderColor': '#4b6a96', 'loopTextColor': '#111827'}}}%%
```

原因：使用者 2026-10-12 看 bootloader流程圖.md 時反映「背景顏色不要用灰黑色，箭頭不要用相近顏色，這樣很難分辨」，要求之後產出流程圖都照這個規則。
