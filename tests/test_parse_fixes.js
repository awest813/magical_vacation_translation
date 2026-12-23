const fs = require('fs');
const path = require('path');
const assert = require('assert');

// Mock glossary
global.glossary = {
  "TEST": "TestValue"
};

const code = fs.readFileSync(path.join(__dirname, '../tools/lib/parse.js'), 'utf8');
eval(code);

function testInsertLineBreaksFix() {
  console.log("Running testInsertLineBreaksFix...");

  // We utilize the fact that itemWidths and characterWidths are global and can be modified.
  // We'll set distinct widths for index 0 and index 0x10.

  const originalItemWidths = [...itemWidths];
  const originalCharWidths = [...characterWidths];

  // Test \87 (Item)
  itemWidths[16] = 1000; // Index 0x10
  itemWidths[0] = 1;     // Index 0x00

  // The script data writes the argument as a separate escape: "\87\10".
  const inputItem = "Start \\87\\10 End";
  // If parsed correctly (0x10), width adds 1000+18 > 160. Result should have newline.
  // If parsed incorrectly, the width is small or NaN and no newline is inserted.

  const resultItem = insertLineBreaks(inputItem, "\n");
  assert.ok(resultItem.includes("\n"), "Should parse \\87\\10 as item 0x10 and trigger line break. Got: " + resultItem);

  // Test \86 (Character)
  // Ensure we don't go out of bounds (characterWidths is short)
  // characterWidths length is 34. Index 16 is fine.
  characterWidths[16] = 1000;
  characterWidths[0] = 1;

  const inputChar = "Start \\86\\10 End";
  const resultChar = insertLineBreaks(inputChar, "\n");
  assert.ok(resultChar.includes("\n"), "Should parse \\86\\10 as character 0x10 and trigger line break. Got: " + resultChar);

  // Restore
  for(let i=0; i<originalItemWidths.length; i++) itemWidths[i] = originalItemWidths[i];
  for(let i=0; i<originalCharWidths.length; i++) characterWidths[i] = originalCharWidths[i];

  // A line with a character name followed by enough text must still wrap:
  // a NaN width would silently disable wrapping for the rest of the line.
  const longLine = "\\86\\03 " + "word ".repeat(40);
  assert.ok(insertLineBreaks(longLine, "\n").includes("\n"),
            "Text after a character name must still be wrapped");

  console.log("testInsertLineBreaksFix passed!");
}

function testInsertLineBreaksFitsBox() {
  console.log("Running testInsertLineBreaksFitsBox...");

  // Narrow glyphs like "'" and "i" are wider in the real font than estimated.
  // No line may exceed the 176 pixels next to the portrait.
  const pixels = (s) => [...s].reduce((sum, c) => sum + fontWidths[c] + 1, 0);
  const text = "it's 'ill' if I'll fill it, ".repeat(12).trim();
  insertLineBreaks(text, "\n").split("\n").forEach((line) => {
    assert.ok(pixels(line) <= 176, `Line is ${pixels(line)} pixels wide: ${line}`);
  });

  console.log("testInsertLineBreaksFitsBox passed!");
}

function testFontWidthsMatchFont() {
  console.log("Running testFontWidthsMatchFont...");

  const font = fs.readFileSync(path.join(__dirname, '../text_rendering/fonts/vwf_widths.bin'));
  Object.keys(fontWidths).forEach((c) => {
    assert.strictEqual(fontWidths[c], font[c.charCodeAt(0)], `Width of '${c}'`);
  });

  console.log("testFontWidthsMatchFont passed!");
}

function testSubstituteMacrosFix() {
  console.log("Running testSubstituteMacrosFix...");

  // Suppress console.log for clean output, as these functions log errors
  const originalLog = console.log;
  console.log = function() {};

  try {
      // Test missing glossary entry
      const inputMissing = "$MISSING$";
      const resultMissing = substituteMacros(inputMissing);
      assert.strictEqual(resultMissing, inputMissing, "Should return original string if glossary entry missing");

      // Test malformed input (odd number of $)
      const inputMalformed = "$TEST";
      const resultMalformed = substituteMacros(inputMalformed);
      assert.strictEqual(resultMalformed, inputMalformed, "Should return original string if '$' is missing");
  } finally {
      console.log = originalLog;
  }

  // Test successful substitution
  const inputSuccess = "Value is $TEST$.";
  const resultSuccess = substituteMacros(inputSuccess);
  assert.strictEqual(resultSuccess, "Value is TestValue.", "Should substitute correctly");

  console.log("testSubstituteMacrosFix passed!");
}

try {
  testInsertLineBreaksFix();
  testInsertLineBreaksFitsBox();
  testFontWidthsMatchFont();
  testSubstituteMacrosFix();
  console.log("All fix verification tests passed!");
} catch (err) {
  console.error("Test failed!");
  console.error(err);
  process.exit(1);
}
