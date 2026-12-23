// Open CAFD Map: entry point for E-Sys started by OpenLauncher (ocm\esys.py launch).
//
// OpenLauncher runs E-Sys's own JRE + classpath with Java's JavaScript runner (jdk.nashorn.tools.Shell)
// as the main class. This script loads the labelling agent, then starts E-Sys exactly as E-Sys.bat
// does (com.bmw.esys.gui.control.Framework). Nothing is installed into E-Sys; an E-Sys started any
// other way never runs this code.
(function () {
  var System = java.lang.System;
  if (String(System.getProperty("ocm.launcher")) !== "1") {
    System.err.println("Open CAFD Map: bootstrap.js must be started by OpenLauncher.");
    System.exit(2);
  }

  // E-Sys keeps your personal settings (window, last page, Log-Viewer folders, ...) in a folder Esys in user.home, and uses
  // user.home for nothing else. For an E-Sys in OpenLauncher's own folder that's its own OpenLauncher folder
  // (ocm/esys.py, own_folder), so every E-Sys keeps its own. The real one stays in ocm.home (esys/macos.js).
  if (System.getProperty("ocm.userhome")) {
    System.setProperty("ocm.home", System.getProperty("user.home"));
    System.setProperty("user.home", System.getProperty("ocm.userhome"));
  }

  // The agent is optional for E-Sys: any problem loading it is logged and E-Sys starts unlabelled.
  try {
    load(String(System.getProperty("ocm.agent")));
  } catch (e) {
    try {
      var w = new java.io.FileWriter(String(System.getProperty("ocm.log")), true);
      w.write("[bootstrap] agent failed to load, starting E-Sys without labels: " + e + "\r\n");
      w.close();
    } catch (e2) {}
  }

  function note(msg) {
    try {
      var w = new java.io.FileWriter(String(System.getProperty("ocm.log")), true);
      w.write("[" + new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss.SSS").format(new java.util.Date()) + "] " + msg + "\r\n");
      w.close();
    } catch (e) {}
  }

  // macOS: E-Sys's settings that OpenLauncher overrides for this start, passed as -Docm.esys.<key>=<value>:
  //  - Path.Home / Path.PsdzHome: config\Esys.properties still has Windows paths (C:\Data);
  //  - skipJavaVersionCheck: E-Sys checks for the exact JRE in its own (Windows) jre\ folder (C009) and has this
  //    setting to skip that check; OpenLauncher starts it with the macOS Java 11 bundled in the app.
  //  - Path.ExternalEditor / Path.Browser: the Mac's own when none is set (esys/bin).
  // They go into E-Sys's settings in memory only, without a change event; keepOut() keeps them out of Esys.properties.
  var ours = [];
  var esysProps = System.getProperties().stringPropertyNames().toArray();
  for (var k = 0; k < esysProps.length; k++) {
    var name = String(esysProps[k]);
    if (name.indexOf("ocm.esys.") !== 0) continue;
    var key = name.substring("ocm.esys.".length), v = String(System.getProperty(name));
    try {
      var PMh = Java.type("com.bmw.esys.commons.PropertyManager");
      PMh.getProperty(key);                             // loads Esys.properties first
      var fh = PMh.class.getDeclaredField("esysPropertiesApp");
      fh.setAccessible(true);
      var own0 = fh.get(null).getProperty(key);
      fh.get(null).setProperty(key, v);
      ours.push({ key: key, value: v, own: own0 });
      note("E-Sys " + key + " for this start: " + v);
    } catch (e) { note("E-Sys " + key + ": couldn't set " + v + ": " + e); }
  }

  // E-Sys saves all its settings to Esys.properties when it closes, and with them the ones above. This puts the file's
  // own value back in what is written, unless it was changed in E-Sys's Options meanwhile.
  function keepOut() {
    var f = Java.type("com.bmw.esys.commons.PropertyManager").class.getDeclaredField("esysPropertiesApp");
    f.setAccessible(true);
    var now = f.get(null);
    var kept = new (Java.extend(java.util.Properties))({
      store: function (out, comments) {
        var copy = new java.util.Properties();
        copy.putAll(kept);
        // Options also "stores" to a byte array, to undo its changes on an error: that copy has to be the real one
        if (!(out instanceof java.io.ByteArrayOutputStream)) {
          ours.forEach(function (o) {
            if (String(copy.getProperty(o.key)) !== o.value) return;
            if (o.own === null) copy.remove(o.key); else copy.setProperty(o.key, o.own);
          });
          restarting();
        }
        copy.store(out, comments);
      }
    });
    kept.putAll(now);
    f.set(null, kept);
  }

  // "Would you like to restart E-Sys now?" (after a change in Options): E-Sys saves its settings, then runs E-Sys.bat
  // with cmd on Windows and refuses on a Mac. So for that last step it is told that this is Windows, and esys/bin/cmd
  // starts it again.
  function restarting() {
    try {
      var on = Java.from(java.lang.Thread.currentThread().getStackTrace()).some(function (e) {
        return String(e.getMethodName()) === "restartEsys" && String(e.getClassName()).indexOf("com.bmw.esys.") === 0;
      });
      if (!on) return;
      note("E-Sys restarts itself");
      var os = Java.from(Java.type("com.bmw.esys.commons.util.SystemUtils").class.getDeclaredFields()).filter(function (f) {
        return /^current_?os$/i.test(String(f.getName()));       // CURRENT_OS from 25.10 on (see _system_class in ocm/patches.py)
      })[0];
      os.setAccessible(true);
      os.set(null, "windows");
    } catch (e) { if (!(e instanceof java.lang.ClassNotFoundException)) note("E-Sys restart: " + e); }   // 3.30 has none, and doesn't look at the system
  }
  try { keepOut(); } catch (e) { note("Esys.properties: couldn't keep OpenLauncher's settings out of it: " + e); }

  // macOS fixes for E-Sys (right-click menus): esys/macos.js next to agent.js
  try {
    load(new java.io.File(new java.io.File(String(System.getProperty("ocm.agent"))).getParentFile(), "macos.js").getPath());
  } catch (e) { note("macos.js failed to load: " + e); }

  // OpenLauncher > Settings > E-Sys language (ocm.esysLanguage = en or de). E-Sys picks its language once while it
  // starts, from language= in config\Esys.properties (LocaleUtils.initLanguage). It's set in E-Sys's settings in
  // memory for that start-up, and E-Sys's own value goes back once its window is up, so E-Sys's Options dialog shows
  // (and saves) what's in the file. Esys.properties is never written.
  var LANG = String(System.getProperty("ocm.esysLanguage") || "");
  if (LANG === "en" || LANG === "de") {
    try {
      var PM = Java.type("com.bmw.esys.commons.PropertyManager");
      var own = PM.getProperty("language");
      PM.setProperty("language", LANG);
      note("E-Sys language for this start: " + LANG + " (Esys.properties has " + (own ? own : "none") + ")");
      var restore = new java.lang.Thread(function () {
        try {
          for (var i = 0; i < 600; i++) {               // up to 5 minutes
            java.lang.Thread.sleep(500);
            var up = Java.from(java.awt.Frame.getFrames()).some(function (f) {
              return f.isShowing() && String(f.getTitle() || "").indexOf("E-Sys") === 0;
            });
            if (!up) continue;
            // straight into E-Sys's settings, without a change event (nothing should react to it)
            var fld = PM.class.getDeclaredField("esysPropertiesApp");
            fld.setAccessible(true);
            var props = fld.get(null);
            if (own) props.setProperty("language", own); else props.remove("language");
            note("E-Sys language: E-Sys's window is up in " + java.util.Locale.getDefault().getLanguage()
                 + ", its own setting is back in memory (" + PM.getProperty("language") + ")");
            return;
          }
        } catch (e) { note("E-Sys language: couldn't put E-Sys's own setting back: " + e); }
      }, "ocm-language");
      restore.setDaemon(true);
      restore.start();
    } catch (e) { note("E-Sys language: couldn't set " + LANG + ", E-Sys uses its own setting: " + e); }
  }

  // E-Sys's main class comes from its own E-Sys.bat (ocm\esys.py). If E-Sys fails while starting, log why and
  // exit: otherwise Java's GUI thread keeps the process alive and the splash screen stays up forever.
  var mainClass = String(System.getProperty("ocm.main") || "com.bmw.esys.gui.control.Framework");
  try {
    Java.type(mainClass).main(Java.to([], "java.lang.String[]"));
  } catch (e) {
    var msg = "[bootstrap] E-Sys " + (System.getProperty("ocm.esysVersion") || "") + " failed to start (" + mainClass + "): " + e;
    System.err.println(msg);
    if (e instanceof java.lang.Throwable) e.printStackTrace();
    try {
      var w2 = new java.io.FileWriter(String(System.getProperty("ocm.log")), true);
      w2.write(msg + "\r\n");
      w2.close();
    } catch (e3) {}
    System.exit(3);
  }
})();
