// Checkbox window for choose.py. Run: osascript -l JavaScript choose_window.js '<json>' [snapshot.png]
// Input: [{"name", "group": bool, "on": bool}]. Prints the ticked positions as JSON, or CANCELLED.
ObjC.import("Cocoa");

const WIDTH = 440, LIST = 380, ROW = 26, HEADER = 30;

function plain(text) {
  return text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[\u0111\u0110]/g, "d").toLowerCase();
}

function label(text, size, bold) {
  const field = $.NSTextField.labelWithString(text);
  field.font = bold ? $.NSFont.boldSystemFontOfSize(size) : $.NSFont.systemFontOfSize(size);
  field.textColor = $.NSColor.secondaryLabelColor;
  return field;
}

function run(argv) {
  const entries = JSON.parse(argv[0]);
  const app = $.NSApplication.sharedApplication;
  app.setActivationPolicy($.NSApplicationActivationPolicyAccessory);

  const content = $.NSView.alloc.initWithFrame($.NSMakeRect(0, 0, WIDTH, LIST));
  const search = $.NSSearchField.alloc.initWithFrame($.NSMakeRect(0, LIST + 34, WIDTH, 28));
  search.placeholderString = "Search";
  search.sendsSearchStringImmediately = true;
  const count = label("", 12, false);
  count.frame = $.NSMakeRect(2, LIST + 8, WIDTH - 4, 18);

  const boxes = entries.map((entry) => {
    const box = $.NSButton.checkboxWithTitleTargetAction(entry.name, $(), null);
    box.state = entry.on ? 1 : 0;
    box.font = $.NSFont.systemFontOfSize(14);
    box.lineBreakMode = $.NSLineBreakByTruncatingTail;
    content.addSubview(box);
    return box;
  });
  // Ticked chats come first when the window opens; rows do not jump while the user is ticking.
  const sections = [["Groups", true], ["People", false]].map(([title, group]) => {
    const rows = entries.map((e, i) => i).filter((i) => entries[i].group === group);
    rows.sort((a, b) => entries[b].on - entries[a].on || a - b);
    const header = label(title, 12, true);
    content.addSubview(header);
    return { header, rows };
  });

  const scroll = $.NSScrollView.alloc.initWithFrame($.NSMakeRect(0, 0, WIDTH, LIST));
  scroll.hasVerticalScroller = true;
  scroll.borderType = $.NSBezelBorder;
  scroll.documentView = content;

  function layout() {
    const wanted = plain(ObjC.unwrap(search.stringValue));
    const visible = sections.map((s) => s.rows.filter((i) => plain(entries[i].name).includes(wanted)));
    const used = visible.reduce((sum, rows) => sum + (rows.length ? HEADER + rows.length * ROW : 0), 12);
    const height = Math.max(used, LIST - 4);
    content.setFrameSize($.NSMakeSize(WIDTH - 20, height));
    boxes.forEach((box) => { box.hidden = true; });
    let y = height - 4; // Cocoa counts from the bottom
    sections.forEach((section, n) => {
      section.header.hidden = !visible[n].length;
      if (!visible[n].length) return;
      y -= HEADER;
      section.header.frame = $.NSMakeRect(10, y + 4, WIDTH - 40, 18);
      for (const i of visible[n]) {
        y -= ROW;
        boxes[i].frame = $.NSMakeRect(12, y, WIDTH - 44, ROW);
        boxes[i].hidden = false;
      }
    });
    content.scrollPoint($.NSMakePoint(0, height));
  }

  function recount() {
    const names = entries.filter((e, i) => Number(boxes[i].state) === 1).map((e) => e.name);
    count.stringValue = names.length ? `${names.length} selected: ${names.join(", ")}` : "Nothing selected";
  }
  count.lineBreakMode = $.NSLineBreakByTruncatingTail;

  ObjC.registerSubclass({
    name: "SignalChooser",
    methods: {
      "search:": { types: ["void", ["id"]], implementation: () => layout() },
      "tick:": { types: ["void", ["id"]], implementation: () => recount() },
    },
  });
  const handler = $.SignalChooser.alloc.init;
  search.target = handler;
  search.action = "search:";
  boxes.forEach((box) => { box.target = handler; box.action = "tick:"; });
  layout();
  recount();

  const view = $.NSView.alloc.initWithFrame($.NSMakeRect(0, 0, WIDTH, LIST + 62));
  [scroll, count, search].forEach((v) => view.addSubview(v));
  const alert = $.NSAlert.alloc.init;
  alert.messageText = "Choose Signal chats";
  alert.informativeText = "The agent can read and reply only in the chats you tick.";
  alert.addButtonWithTitle("Save");
  alert.addButtonWithTitle("Cancel");
  const symbol = $.NSImage.imageWithSystemSymbolNameAccessibilityDescription("bubble.left.and.bubble.right.fill", "Chats");
  alert.icon = symbol.imageWithSymbolConfiguration($.NSImageSymbolConfiguration.configurationWithPointSizeWeight(40, 0));
  alert.accessoryView = view;
  alert.layout;
  alert.window.level = $.NSFloatingWindowLevel;
  alert.window.initialFirstResponder = search;

  if (argv[1]) { // tests: type a search or tick through the real handlers, then draw instead of waiting
    const steps = JSON.parse(argv[2] || "{}");
    (steps.click || []).forEach((i) => boxes[i].performClick(null));
    if (steps.search) { search.stringValue = steps.search; search.sendActionTo(search.action, search.target); }
    const frame = alert.window.contentView;
    const image = frame.bitmapImageRepForCachingDisplayInRect(frame.bounds);
    frame.cacheDisplayInRectToBitmapImageRep(frame.bounds, image);
    image.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $()).writeToFileAtomically(argv[1], true);
  } else {
    app.activateIgnoringOtherApps(true);
    if (Number(alert.runModal) !== 1000) return "CANCELLED";
  }
  return JSON.stringify(entries.map((e, i) => i).filter((i) => Number(boxes[i].state) === 1));
}
