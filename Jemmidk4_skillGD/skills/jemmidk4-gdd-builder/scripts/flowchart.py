"""Mermaid → PNG flowcharts for GDD 'Flow' cells.

render(mmd, out_dir) -> png path   (cached by content hash; needs `mmdc` = @mermaid-js/mermaid-cli)
Write charts as `flowchart LR` (wide cells) with these classes:
  start/end: :::io   decision: {…}:::q   good outcome: :::ok   fail/loss: :::bad   money/IAP: :::pay
"""
import hashlib, json, os, subprocess, shutil

CFG = {"theme": "base", "flowchart": {"curve": "basis", "nodeSpacing": 28, "rankSpacing": 34, "padding": 8},
       "themeVariables": {"fontFamily": "Arial", "fontSize": "15px", "primaryColor": "#EEF2FB",
                          "primaryBorderColor": "#3F4766", "primaryTextColor": "#1D2233", "lineColor": "#3F4766",
                          "edgeLabelBackground": "#FFFFFF"}}
CLASSES = """
classDef io fill:#E2F5E9,stroke:#2F8F5B,color:#1D2233;
classDef q fill:#FFF4D6,stroke:#B7791F,color:#1D2233;
classDef ok fill:#DFF3FF,stroke:#1F5FA8,color:#1D2233;
classDef bad fill:#FDE2E2,stroke:#C8324B,color:#1D2233;
classDef pay fill:#F1E8FF,stroke:#6B4FBB,color:#1D2233;
"""


def render(mmd, out_dir, width=1100):
    if not shutil.which('mmdc'):
        raise RuntimeError('mmdc (mermaid-cli) not found: npm i -g @mermaid-js/mermaid-cli')
    os.makedirs(out_dir, exist_ok=True)
    src = mmd.strip() + '\n' + CLASSES
    h = hashlib.sha1(src.encode()).hexdigest()[:12]
    png = os.path.join(out_dir, f'flow_{h}.png')
    if os.path.exists(png):
        return png
    mf = os.path.join(out_dir, f'flow_{h}.mmd'); cf = os.path.join(out_dir, 'mermaid_cfg.json')
    open(mf, 'w').write(src); json.dump(CFG, open(cf, 'w'))
    r = subprocess.run(['mmdc', '-i', mf, '-o', png, '-c', cf, '-b', 'white', '-s', '2', '-w', str(width)], capture_output=True, text=True)
    if r.returncode or not os.path.exists(png):
        raise RuntimeError(f'mermaid failed for {mf}:\n{r.stderr[-800:]}')
    return png


def place(ws, ref, png, max_w=860, max_h=360, text=None):
    """Put the flowchart picture in a Flow cell; the text version goes into the cell comment."""
    from gddlib import img, note, anchor
    c = anchor(ws, ref)
    if text:
        c.value = None
        note(ws, ref, text)
    return img(ws, ref, png, max_w, max_h)
