This directory stores code used to modify how the game renders text on-screen.

vwf_sprite: This hacks the sprite-based text rendering routine used mostly for
           the menu to render a variable width font.
vwf_menu: This hacks the tile-based text rendering routine used in the menu to
          render a variable width font.
vwf_script: This hacks the tile-based text rendering routine used for the
            script to render a variable width font.

RAM used:
0x203FFF0 [byte] = shift variable shared by vwf_script, vwf_menu and battle text

Real hardware doesn't guarantee that RAM is zeroed at startup, so a variable has
to be initialized before its first use. FN_RAM_CLEAR and the newline routine
reset the shift variable.


-----------------------------------------------------
0x0800D370: Subroutine to draw icon.
0x0800CFCC: Subroutine to draw glyph.

0x0200B514: Current tile index.
