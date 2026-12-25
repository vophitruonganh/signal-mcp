// Form window for windows.py. Run: osascript -l JavaScript form_window.js '<json>' [snapshot.png '<steps>']
// Input: {title, info, icon, width, save, rows: [...]}. Prints {id: value} as JSON, or CANCELLED.
// Text comes from other people too, so it is only ever set as a value, never run.
ObjC.import("Cocoa");

const ROW = 32, MAX_LIST = 520;

function label(text, size, bold, color) {
  const field = $.NSTextField.labelWithString(text);
  field.font = bold ? $.NSFont.boldSystemFontOfSize(size) : $.NSFont.systemFontOfSize(size);
  if (color) field.textColor = color;
  field.lineBreakMode = $.NSLineBreakByTruncatingTail;
  return field;
}

function textArea(value, frame, editable) {
  const scroll = $.NSScrollView.alloc.initWithFrame(frame);
  scroll.hasVerticalScroller = true;
  scroll.borderType = $.NSBezelBorder;
  const text = $.NSTextView.alloc.initWithFrame($.NSMakeRect(0, 0, frame.size.width - 18, frame.size.height));
  text.richText = false;
  text.automaticQuoteSubstitutionEnabled = false;
  text.font = $.NSFont.systemFontOfSize(13);
  text.string = value;
  text.editable = editable;
  text.verticallyResizable = true;
  text.autoresizingMask = $.NSViewWidthSizable;
  text.textContainer.widthTracksTextView = true;
  scroll.documentView = text;
  return { scroll, text };
}

function run(argv) {
  const spec = JSON.parse(argv[0]);
  const app = $.NSApplication.sharedApplication;
  app.setActivationPolicy($.NSApplicationActivationPolicyAccessory);
  const width = spec.width || 720, inner = width - 24, side = 170;
  const grey = $.NSColor.secondaryLabelColor, accent = $.NSColor.controlAccentColor;
  const heightOf = (row) => ({ header: 34, columns: 20, grid: ROW, check: 28 }[row.type]
    || (row.label ? 22 : 0) + (row.lines || 3) * 17 + 14);
  const total = spec.rows.reduce((sum, row) => sum + heightOf(row), 8);
  const height = Math.max(total, 60);
  const content = $.NSView.alloc.initWithFrame($.NSMakeRect(0, 0, inner, height));
  const read = {}, set = {};

  let y = height; // Cocoa counts from the bottom
  for (const row of spec.rows) {
    const h = heightOf(row);
    y -= h;
    const add = (view, x, dy, w, vh) => { view.frame = $.NSMakeRect(x, y + dy, w, vh); content.addSubview(view); };
    const mark = row.changed ? accent : null;
    if (row.type === "header") add(label(row.text, 13, true, grey), 6, 4, inner - 12, 18);
    if (row.type === "columns") {
      const w = (inner - side - 10) / row.labels.length;
      row.labels.forEach((text, i) => add(label(text, 11, false, grey), side + 8 + i * w, 0, w - 8, 16));
    }
    if (row.type === "grid") {
      add(label((row.changed ? "\u25CF " : "") + row.label, 13, !!row.changed, mark), 6, 7, side - 8, 18);
      const w = (inner - side - 10) / row.cells.length;
      row.cells.forEach((cell, i) => {
        const x = side + 4 + i * w;
        if (cell.options) {
          const popup = $.NSPopUpButton.alloc.initWithFramePullsDown($.NSMakeRect(0, 0, w, 26), false);
          // Items are added one by one: addItemWithTitle would merge equal titles.
          cell.options.forEach((o) => popup.menu.addItem($.NSMenuItem.alloc.initWithTitleActionKeyEquivalent(o, null, "")));
          popup.selectItemAtIndex(Math.max(0, cell.options.indexOf(cell.value)));
          add(popup, x, 2, w - 6, 26);
          read[cell.id] = () => cell.options[Number(popup.indexOfSelectedItem)];
          set[cell.id] = (v) => popup.selectItemAtIndex(cell.options.indexOf(v));
        } else {
          const field = $.NSTextField.textFieldWithString(cell.value || "");
          field.placeholderString = cell.hint || "";
          add(field, x + 3, 4, w - 12, 23);
          read[cell.id] = () => ObjC.unwrap(field.stringValue);
          set[cell.id] = (v) => { field.stringValue = v; };
        }
      });
    }
    if (row.type === "check") {
      const box = $.NSButton.checkboxWithTitleTargetAction(row.label, $(), null);
      box.state = row.value ? 1 : 0;
      add(box, 6, 4, inner - 12, 20);
      read[row.id] = () => Number(box.state) === 1;
      set[row.id] = (v) => { box.state = v ? 1 : 0; };
    }
    if (row.type === "area" || row.type === "note") {
      const top = row.label ? 22 : 0;
      if (row.label) add(label((row.changed ? "\u25CF " : "") + row.label, 13, !!row.changed, mark), 6, h - 20, inner - 12, 18);
      const { scroll, text } = textArea(row.value, $.NSMakeRect(8, y + 6, inner - 16, h - top - 10), row.type === "area");
      content.addSubview(scroll);
      if (row.type === "area") {
        read[row.id] = () => ObjC.unwrap(text.string);
        set[row.id] = (v) => { text.string = v; };
      }
    }
  }

  const shown = Math.min(height, MAX_LIST);
  const scroll = $.NSScrollView.alloc.initWithFrame($.NSMakeRect(0, 0, width, shown));
  scroll.hasVerticalScroller = height > shown;
  scroll.drawsBackground = false;
  scroll.documentView = content;
  content.scrollPoint($.NSMakePoint(0, height));

  const alert = $.NSAlert.alloc.init;
  alert.messageText = spec.title;
  alert.informativeText = spec.info || "";
  const save = alert.addButtonWithTitle(spec.save || "Save");
  const cancel = alert.addButtonWithTitle("Cancel");
  if (spec.careful) { save.keyEquivalent = ""; cancel.keyEquivalent = "\u001b"; } // Return must not approve
  const symbol = $.NSImage.imageWithSystemSymbolNameAccessibilityDescription(spec.icon || "slider.horizontal.3", spec.title);
  alert.icon = symbol.imageWithSymbolConfiguration($.NSImageSymbolConfiguration.configurationWithPointSizeWeight(40, 0));
  alert.accessoryView = scroll;
  alert.layout;
  alert.window.level = $.NSFloatingWindowLevel;

  if (argv[1]) { // tests: fill in some values, then draw instead of waiting
    const steps = JSON.parse(argv[2] || "{}");
    Object.keys(steps).forEach((id) => set[id](steps[id]));
    const frame = alert.window.contentView;
    const image = frame.bitmapImageRepForCachingDisplayInRect(frame.bounds);
    frame.cacheDisplayInRectToBitmapImageRep(frame.bounds, image);
    image.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $()).writeToFileAtomically(argv[1], true);
  } else {
    app.activateIgnoringOtherApps(true);
    if (Number(alert.runModal) !== 1000) return "CANCELLED";
  }
  const result = {};
  Object.keys(read).forEach((id) => { result[id] = read[id](); });
  return JSON.stringify(result);
}
