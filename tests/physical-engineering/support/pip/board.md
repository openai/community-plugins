# Reproduce the Pip board image

Build the [eye board](../../../../plugins/physical-engineering/references/pip/eyes.py) with KiCad 9.0.2. Run the commands below in its output directory with `PE_KICAD_CLI` set and `rsvg-convert` (librsvg) on PATH.

The image overlays the two copper layers. Coral shows front traces and blue shows back traces. Gold marks openings in the front solder mask. White shows front silkscreen, including the smile. The substitutions change KiCad’s default plot colors and mask opacity for contrast. All geometry comes from the saved layout.

```sh
KICAD_CONFIG_HOME="$PWD/settings" "$PE_KICAD_CLI" pcb export svg \
  --exclude-drawing-sheet --page-size-mode 2 --mode-single \
  --layers B.Cu,F.Cu,F.Mask,F.Silkscreen,Edge.Cuts \
  -o eyes.svg project/eyes.kicad_pcb
sed -e 's/#C83434/#ff725a/g' -e 's/#4D7FC4/#60c4ff/g' \
    -e 's/#F2EDA1/#fffeec/g' -e 's/#D864FF/#ffca58/g' \
    -e 's/fill-opacity:0.4000/fill-opacity:1.0000/g' \
    -e 's/#FFFFFF/#13232d/g' -e 's/#D0D2CD/#9ec4cc/g' eyes.svg |
  rsvg-convert -b '#13232d' -w 1600 --page-width 1760 --page-height 960 \
    --left 80 --top 60 -o pip-board.png
```

Compare the result with the layout before replacing `plugins/physical-engineering/assets/pip-board.png`.
