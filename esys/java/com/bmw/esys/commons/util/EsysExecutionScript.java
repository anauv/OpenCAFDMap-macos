package com.bmw.esys.commons.util;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * Where E-Sys 23.04 and newer look for the script they were started with, and for the maximum HTTP throughput in it.
 * E-Sys's own class only knows Windows and Linux and stops E-Sys on a Mac ("operation system Mac OS X is not
 * supported"). This one takes its place (ocm/esys.py puts it first on the classpath) and uses the script that comes with
 * the E-Sys: E-Sys.bat or E-Sys.sh, the one OpenLauncher reads E-Sys's start options from as well.
 */
public final class EsysExecutionScript {
    private static final String OPTION = "OPTION_HTTP_MAXTHROUGHPUT=", ARGUMENT = "-DmaxHttpThroughput=";

    public static File getEsysExecScriptBasedOnOs() {
        for (String folder : new String[] {"../..", "."})              // E-Sys runs in lib/environment
            for (String name : new String[] {"E-Sys.bat", "E-Sys.sh"}) {
                File f = new File(folder, name);
                if (f.isFile()) return f;
            }
        return new File("../..", "E-Sys.bat");
    }

    public static String getEsysExecutableName() {
        return getEsysExecScriptBasedOnOs().getName();
    }

    public static String getStringOptionHttpMaxThroughputBasedOnOs() {
        return getEsysExecutableName().endsWith(".bat") ? "set " + OPTION : OPTION;
    }

    /** For E-Sys's log file, which cuts the value out of this text by its position. */
    public static Object getDmaxHttpThroughput() {
        String text = "value of JVM arg -DmaxHttpThroughput from E-Sys.bat/E-Sys.sh: ", option = getStringOptionHttpMaxThroughputBasedOnOs();
        try {
            for (String line : read(getEsysExecScriptBasedOnOs()).split("\r?\n"))
                if (line.startsWith(option)) return text + line.substring(option.length());
        } catch (IOException e) {
            // as without the option
        }
        return text + "not found";
    }

    /** Options > Connections in 23.04-24.06: the value goes into the script, where the next start reads it. */
    public static void rewriteMaxHttpThroughputInEsysExecScript(String value) {
        try {
            if (!value.isEmpty() && Integer.parseInt(value) < 1024) throw error("C1037", null);
        } catch (NumberFormatException e) {
            throw error("C1038", null);
        }
        File script = getEsysExecScriptBasedOnOs();
        String option = getStringOptionHttpMaxThroughputBasedOnOs(), text;
        try {
            text = read(script);
        } catch (IOException e) {
            throw error("C917", e, "macOS", script.getAbsolutePath());
        }
        StringBuilder out = new StringBuilder();
        for (String line : text.split("(?<=\n)")) {
            String end = line.endsWith("\r\n") ? "\r\n" : line.endsWith("\n") ? "\n" : "";
            out.append(line.startsWith(option) ? option + (value.isEmpty() ? "" : ARGUMENT + value) + end : line);
        }
        if (out.toString().equals(text)) return;
        try {
            Files.write(script.toPath(), out.toString().getBytes(StandardCharsets.ISO_8859_1));
        } catch (IOException e) {
            throw error("C916", e, "macOS", script.getAbsolutePath());
        }
    }

    private static String read(File f) throws IOException {
        return new String(Files.readAllBytes(f.toPath()), StandardCharsets.ISO_8859_1);     // every byte stays as it is
    }

    /** E-Sys's own exception with one of its own messages, thrown as is: E-Sys shows it like its other errors. */
    private static RuntimeException error(String code, Throwable cause, Object... values) {
        Throwable t;
        try {
            t = (Throwable) Class.forName("com.bmw.esys.commons.exception.EsysException")
                    .getConstructor(String.class, Object[].class, Throwable.class).newInstance(code, values, cause);
        } catch (ReflectiveOperationException e) {
            t = new IllegalStateException(code, cause);
        }
        return EsysExecutionScript.<RuntimeException>unchecked(t);
    }

    @SuppressWarnings("unchecked")
    private static <T extends Throwable> T unchecked(Throwable t) throws T {
        throw (T) t;
    }
}
