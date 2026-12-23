// Regenerates text/*.bin from text/_*.json without a browser.
//
//   node tools/export_text.js          write the binaries
//   node tools/export_text.js --check  only verify that they are up to date
//
// This runs the exporters of the browser editors (tools/translate/*/main.js)
// unmodified behind a stub DOM, so the output is identical to the editors'.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.join(__dirname, '..');

const EDITORS = [
  {name: 'script', data: 'script', run: 'exportBinary()'},
  {name: 'cutscene', data: 'script', run: 'exportBinary()'},
  {name: 'character_cutscene', data: 'script', run: 'exportBinary()'},
  {name: 'battle_text', data: 'battle_text', run: 'exportBinary()'},
  {name: 'menu', data: 'menus', run: 'exportAll()'},
  {name: 'names', data: 'names', run: 'exportAll()'}
];

// Returns {files: {filename: Buffer}, problems: [string]}.
function exportEditor(editor) {
  const files = {};
  const problems = [];
  const context = vm.createContext({
    // The exporters log overflows, truncations and unknown macros.
    console: {
      log: (...args) => {
        const message = args.join(' ');
        if (!/^Exported /.test(message)) problems.push(message);
      }
    },
    window: {setInterval: () => {}},
    document: {
      addEventListener: () => {},
      getElementById: () => ({addEventListener: () => {}})
    },
    Blob: function(parts) { this.data = parts[0]; },
    saveAs: (blob, filename) => {
      files[filename] = Buffer.from(blob.data.buffer);
    }
  });

  ['tools/lib/glossary.js',
   'tools/lib/parse.js',
   `tools/translate/${editor.name}/main.js`].forEach((file) => {
    vm.runInContext(fs.readFileSync(path.join(ROOT, file), 'utf8'), context, file);
  });

  context[editor.data] =
      JSON.parse(fs.readFileSync(path.join(ROOT, `text/_${editor.name}.json`), 'utf8'));
  vm.runInContext(editor.run, context);
  return {files, problems};
}

function main() {
  const check = process.argv.includes('--check');
  const outputs = {};
  let failed = false;

  EDITORS.forEach((editor) => {
    const {files, problems} = exportEditor(editor);
    problems.forEach((problem) => {
      console.error(`ERROR: ${editor.name}: ${problem}`);
      failed = true;
    });
    Object.assign(outputs, files);
  });

  // Don't write anything if some of the text is broken or doesn't fit.
  if (failed) process.exit(1);

  Object.keys(outputs).forEach((filename) => {
    const file = path.join(ROOT, 'text', filename);
    if (fs.existsSync(file) && fs.readFileSync(file).equals(outputs[filename])) return;
    if (check) {
      console.error(`ERROR: text/${filename} is out of date. Run "make text".`);
      failed = true;
    } else {
      fs.writeFileSync(file, outputs[filename]);
      console.log(`Updated text/${filename}`);
    }
  });

  if (failed) process.exit(1);
  console.log(`${Object.keys(outputs).length} text binaries are up to date.`);
}

main();
