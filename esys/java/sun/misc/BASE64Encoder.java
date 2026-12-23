package sun.misc;

import java.util.Base64;

/** Java 8 had this class and Java 9 dropped it; PsdZ in E-Sys 3.30-3.38 still calls it. Same output as on Windows. */
public class BASE64Encoder {
    private static final int LINE = 57;                     // bytes in a line of 76 characters

    public String encode(byte[] data) {                     // a full last line ends with a line break, others don't
        String s = Base64.getMimeEncoder().encodeToString(data);
        return data.length > 0 && data.length % LINE == 0 ? s + "\r\n" : s;
    }

    public String encodeBuffer(byte[] data) {               // the last line always ends with a line break
        return data.length > 0 ? Base64.getMimeEncoder().encodeToString(data) + "\r\n" : "";
    }
}
