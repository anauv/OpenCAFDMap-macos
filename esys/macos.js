// OpenLauncher for macOS: fixes for running E-Sys (a Windows Swing program) on a Mac. Loaded by esys/bootstrap.js
// before E-Sys's main class, only in E-Sys started by OpenLauncher. Nothing in E-Sys is changed.
//
// 1. Right-click menus. E-Sys opens its context menus (CAFD/ECU trees, tables) in mouseReleased when
//    MouseEvent.isPopupTrigger() is true. On Windows the release of the right button is the popup trigger; on macOS
//    Java sets it on the press only, so E-Sys never shows its menus. The release of a right click (or a Control-click)
//    is marked as the popup trigger as well, the way Windows does.
// 2. Finder file dialogs (-Docm.mac.nativeDialogs=1, the default). E-Sys opens and saves files with Swing's
//    JFileChooser. When one opens, it's moved out of sight and macOS's own open/save panel (java.awt.FileDialog) is
//    shown instead, with the chooser's folder, file name, filter and mode; the result goes back into the chooser
//    (approveSelection / cancelSelection), so E-Sys continues exactly as if its own dialog had been used.
// 3. Modern look (-Docm.mac.theme=light|dark, Settings > Modern look): FlatLaf's macOS theme for E-Sys's Swing UI,
//    and esys/look.js for what E-Sys draws itself (icons, sidebar, frames, fixed colours).
// 4. The menu bar and JavaFX. Modules such as the Anflash-Editor load on JavaFX's thread, which on a Mac is the main
//    thread. If E-Sys changes its menus at that moment, the two wait for each other and E-Sys freezes for good. E-Sys's
//    menu bar now first lets JavaFX finish what it's doing.
// 5. Coding values (esys/values.js): readable names and wide, easy to click fields in the FDL-Editor.
// 1 and 2 work through one EventQueue pushed in front of AWT's.
(function () {
  var System = java.lang.System;
  if (String(System.getProperty("os.name")).indexOf("Mac") !== 0) return;
  var ME = java.awt.event.MouseEvent, IE = java.awt.event.InputEvent, WE = java.awt.event.WindowEvent;
  var JFC = javax.swing.JFileChooser, FD = java.awt.FileDialog, File = java.io.File;
  var NATIVE = String(System.getProperty("ocm.mac.nativeDialogs", "1")) !== "0";

  function note(msg) {
    try {
      var w = new java.io.FileWriter(String(System.getProperty("ocm.log")), true);
      w.write("[" + new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS").format(new java.util.Date()) + "] "
              + msg + "\r\n");
      w.close();
    } catch (e) {}
  }

  // ---------------------------------------------------------------- 3. modern look (-Docm.mac.theme=light|dark)
  // E-Sys only picks a look-and-feel on Windows and Linux (Framework.initLookAndFeel); on a Mac it keeps Swing's
  // default. FlatLaf's macOS theme (com.formdev.flatlaf, Apache 2.0, on the classpath when this is on) is set before
  // E-Sys builds its window, with a few defaults for a calmer, Mac-like E-Sys.
  var THEME = String(System.getProperty("ocm.mac.theme", ""));
  if (THEME === "light" || THEME === "dark") {
    try {
      var UIM = javax.swing.UIManager, Ins = java.awt.Insets;
      var laf = THEME === "dark" ? "com.formdev.flatlaf.themes.FlatMacDarkLaf" : "com.formdev.flatlaf.themes.FlatMacLightLaf";
      System.setProperty("flatlaf.menuBarEmbedded", "false");
      UIM.setLookAndFeel(laf);
      var put = function (k, v) { UIM.put(k, v); };
      put("Component.arc", 8); put("Button.arc", 8); put("TextComponent.arc", 6); put("ProgressBar.arc", 6);
      put("Component.focusWidth", 1); put("Button.margin", new Ins(3, 7, 3, 7)); put("Component.innerFocusWidth", 0);
      put("ScrollBar.showButtons", false); put("ScrollBar.width", 10); put("ScrollBar.thumbArc", 999);
      put("ScrollBar.thumbInsets", new Ins(2, 2, 2, 2)); put("ScrollPane.smoothScrolling", true);
      put("Tree.rowHeight", 22); put("Table.rowHeight", 24); put("List.cellMargins", new Ins(3, 7, 3, 7));
      put("Table.showHorizontalLines", true); put("Table.showVerticalLines", false);
      put("Table.intercellSpacing", new java.awt.Dimension(0, 1)); put("TableHeader.height", 26);
      put("TabbedPane.showTabSeparators", false); put("TabbedPane.tabHeight", 30); put("TabbedPane.tabSelectionHeight", 2);
      if (THEME === "dark") {            // fields a little clearer than the theme has them
        put("Component.borderColor", new javax.swing.plaf.ColorUIResource(0x48484A));
        put("TextField.inactiveBackground", new javax.swing.plaf.ColorUIResource(0x252527));
      }
      put("SplitPane.dividerSize", 6); put("SplitPaneDivider.style", "plain");
      put("TitlePane.unifiedBackground", true); put("ToolBar.borderMargins", new Ins(4, 6, 4, 6));
      put("OptionPane.showIcon", true); put("OptionPane.buttonMinimumWidth", 80);
      var here = new java.io.File(String(System.getProperty("ocm.agent"))).getParentFile();
      load(new java.io.File(here, "look.js").getPath())({ dark: THEME === "dark", note: note, dir: here });
      note("macOS: modern look (" + THEME + ")");
    } catch (eTheme) {
      note("macOS: modern look not active: " + eTheme);
    }
  }

  // ---------------------------------------------------------------- 4. the menu bar and JavaFX
  // Menubar looks up the menu in its map right before every change, without holding any lock: the moment to wait.
  function menuGuard() {
    var Latch = java.util.concurrent.CountDownLatch, Fx = Java.type("javafx.application.Platform");
    function letFxFinish() {
      if (!java.awt.EventQueue.isDispatchThread() || java.lang.Thread.holdsLock(guarded.getTreeLock())) return;
      var done = new Latch(1);
      Fx.runLater(function () { done.countDown(); });
      done.await(2, java.util.concurrent.TimeUnit.SECONDS);     // never longer: then it's as it was without this
    }
    var guarded = null;
    var t = new javax.swing.Timer(300, function () {
      try {
        var fr = java.awt.Frame.getFrames();
        for (var i = 0; i < fr.length; i++) {
          var bar = fr[i] instanceof javax.swing.JFrame && fr[i].getRootPane() ? fr[i].getJMenuBar() : null;
          if (!bar || String(bar.getClass().getName()) !== "com.bmw.esys.gui.control.programframe.Menubar") continue;
          var f = bar.getClass().getDeclaredField("actionarrayMapping");
          f.setAccessible(true);
          var GuardedMap = Java.extend(java.util.HashMap), own = f.get(bar);
          if (!own) return;                                     // E-Sys is still building it: next time
          t.stop();
          guarded = bar;
          var map = new GuardedMap(own) { get: function (k) { try { letFxFinish(); } catch (e) {} return own.get(k); } };
          f.set(bar, map);
          note("macOS: menu bar waits for JavaFX");
          return;
        }
      } catch (e) { t.stop(); note("macOS: menu bar guard not active: " + e); }
    });
    t.start();
  }
  if (String(System.getProperty("apple.laf.useScreenMenuBar")) === "true") menuGuard();

  // ---------------------------------------------------------------- 5. coding values
  try {
    load(new java.io.File(new java.io.File(String(System.getProperty("ocm.agent"))).getParentFile(), "values.js").getPath())({ note: note });
  } catch (eValues) { note("Coding values: not active: " + eValues); }

  // ---------------------------------------------------------------- 1. right-click menus
  function popupRelease(e) {
    if (!(e instanceof ME) || e.getID() !== ME.MOUSE_RELEASED || e.isPopupTrigger()) return null;
    var ctrlClick = e.getButton() === ME.BUTTON1 && (e.getModifiersEx() & IE.CTRL_DOWN_MASK) !== 0;
    if (e.getButton() !== ME.BUTTON3 && !ctrlClick) return null;
    return new ME(e.getComponent(), e.getID(), e.getWhen(), e.getModifiers(), e.getX(), e.getY(),
                  e.getXOnScreen(), e.getYOnScreen(), e.getClickCount(), true, e.getButton());
  }

  // ---------------------------------------------------------------- 2. Finder file dialogs
  function findChooser(c) {
    if (c instanceof JFC) return c;
    if (!(c instanceof java.awt.Container)) return null;
    var kids = c.getComponents();
    for (var i = 0; i < kids.length; i++) {
      var f = findChooser(kids[i]);
      if (f) return f;
    }
    return null;
  }

  function isSave(ch) {
    if (ch.getDialogType() === JFC.SAVE_DIALOG) return true;
    var t = String(ch.getApproveButtonText() || ch.getDialogTitle() || "").toLowerCase();
    return ch.getDialogType() === JFC.CUSTOM_DIALOG && /save|speicher|export/.test(t);
  }

  function nativeDialog(dlg, ch) {
    var owner = dlg.getOwner();
    var frame = owner instanceof java.awt.Frame ? owner : null;
    var save = isSave(ch);
    var dirsOnly = ch.getFileSelectionMode() === JFC.DIRECTORIES_ONLY;
    var title = ch.getDialogTitle() || ch.getUI().getDialogTitle(ch) || (save ? "Save" : "Open");
    var fd = owner instanceof java.awt.Dialog ? new FD(owner, title, save ? FD.SAVE : FD.LOAD)
                                              : new FD(frame, title, save ? FD.SAVE : FD.LOAD);
    var dir = ch.getCurrentDirectory(), sel = ch.getSelectedFile();
    if (sel && sel.getParentFile()) dir = sel.getParentFile();
    if (dir) fd.setDirectory(dir.getPath());
    if (sel) fd.setFile(sel.getName());
    var filter = ch.getFileFilter();
    if (filter && filter !== ch.getAcceptAllFileFilter() && !dirsOnly) {
      fd.setFilenameFilter(function (d, name) {
        var f = new File(d, name);
        return f.isDirectory() || filter.accept(f);
      });
    }
    if (!save && ch.isMultiSelectionEnabled() && !dirsOnly) fd.setMultipleMode(true);
    if (dirsOnly) System.setProperty("apple.awt.fileDialogForDirectories", "true");
    try {
      fd.setVisible(true);                                  // modal: macOS's own panel
    } finally {
      if (dirsOnly) System.clearProperty("apple.awt.fileDialogForDirectories");
    }
    var files = fd.getFiles();
    if (!files || files.length === 0) {
      ch.cancelSelection();
      return "cancelled";
    }
    var first = files[0];
    if (first.getParentFile()) ch.setCurrentDirectory(first.getParentFile());
    if (ch.isMultiSelectionEnabled()) ch.setSelectedFiles(files);
    ch.setSelectedFile(first);
    ch.approveSelection();
    return (save ? "saved as " : "opened ") + first.getPath() + (files.length > 1 ? " (+" + (files.length - 1) + ")" : "");
  }

  function onWindowOpened(e) {
    if (!NATIVE || !(e instanceof WE) || e.getID() !== WE.WINDOW_OPENED) return;
    var dlg = e.getWindow();
    if (!(dlg instanceof javax.swing.JDialog) || !dlg.isModal()) return;
    var ch = findChooser(dlg.getContentPane());
    if (!ch || ch.getClientProperty("ocm.native") === false) return;
    var where = dlg.getBounds();
    dlg.setBounds(-30000, -30000, 1, 1);                    // E-Sys's own chooser out of sight (it stays open)
    javax.swing.SwingUtilities.invokeLater(function () {
      try {
        note("macOS file dialog: " + nativeDialog(dlg, ch));
      } catch (x) {
        note("macOS file dialog failed, E-Sys's own dialog is used: " + x);
        dlg.setBounds(where);
        ch.putClientProperty("ocm.native", false);
      }
    });
  }

  try {
    var Queue = Java.extend(java.awt.EventQueue);
    var q = new Queue() {
      dispatchEvent: function (e) {
        var fixed = null;
        try { fixed = popupRelease(e); } catch (x) {}
        Java.super(q).dispatchEvent(fixed || e);
        try { onWindowOpened(e); } catch (x) { note("macOS file dialog: " + x); }
      }
    };
    java.awt.Toolkit.getDefaultToolkit().getSystemEventQueue().push(q);
    note("macOS: right-click menus enabled" + (NATIVE ? "; Finder file dialogs enabled" : ""));
  } catch (e) {
    note("macOS: fixes not active: " + e);
  }
})();
