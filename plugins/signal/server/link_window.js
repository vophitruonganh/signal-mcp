// QR code window for choose.py. Run: osascript -l JavaScript link_window.js [snapshot.png]
// The link is read from stdin, so it never shows up in the process list. choose.py closes the window.
ObjC.import("Cocoa");
ObjC.import("CoreImage");

const SIZE = 300;

function qr(text) {
  const filter = $.CIFilter.filterWithName("CIQRCodeGenerator");
  filter.setValueForKey($(text).dataUsingEncoding($.NSUTF8StringEncoding), "inputMessage");
  filter.setValueForKey("M", "inputCorrectionLevel");
  const small = filter.valueForKey("outputImage");
  const scale = Math.floor(SIZE * 2 / small.extent.size.width);
  const image = small.imageByApplyingTransform($.CGAffineTransformMakeScale(scale, scale));
  const result = $.NSImage.alloc.initWithSize($.NSMakeSize(SIZE, SIZE));
  result.addRepresentation($.NSBitmapImageRep.alloc.initWithCIImage(image));
  return result;
}

function run(argv) {
  const input = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile;
  const uri = $.NSString.alloc.initWithDataEncoding(input, $.NSUTF8StringEncoding).js.trim();
  const app = $.NSApplication.sharedApplication;
  app.setActivationPolicy($.NSApplicationActivationPolicyAccessory);

  // Always black on white with a margin: phones cannot read a code drawn on a dark window.
  const card = $.NSBox.alloc.initWithFrame($.NSMakeRect(0, 0, SIZE + 40, SIZE + 40));
  card.boxType = $.NSBoxCustom;
  card.titlePosition = $.NSNoTitle;
  card.borderWidth = 0;
  card.cornerRadius = 12;
  card.fillColor = $.NSColor.whiteColor;
  card.contentViewMargins = $.NSMakeSize(0, 0);
  const code = $.NSImageView.alloc.initWithFrame($.NSMakeRect(20, 20, SIZE, SIZE));
  code.image = qr(uri);
  card.addSubview(code);

  const alert = $.NSAlert.alloc.init;
  alert.messageText = "Connect your Signal";
  alert.informativeText = "1. Open Signal on your phone\n2. Tap Settings, then Linked devices\n" +
    "3. Tap Link new device and scan this code\n\nThis window closes by itself. Never share the code.";
  alert.addButtonWithTitle("Cancel");
  const symbol = $.NSImage.imageWithSystemSymbolNameAccessibilityDescription("iphone", "Phone");
  alert.icon = symbol.imageWithSymbolConfiguration($.NSImageSymbolConfiguration.configurationWithPointSizeWeight(40, 0));
  alert.accessoryView = card;
  alert.layout;
  alert.window.level = $.NSFloatingWindowLevel;

  if (argv[0]) { // tests: draw instead of waiting
    const frame = alert.window.contentView;
    const image = frame.bitmapImageRepForCachingDisplayInRect(frame.bounds);
    frame.cacheDisplayInRectToBitmapImageRep(frame.bounds, image);
    image.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $()).writeToFileAtomically(argv[0], true);
    return "DRAWN";
  }
  app.activateIgnoringOtherApps(true);
  alert.runModal;
  return "CANCELLED";
}
