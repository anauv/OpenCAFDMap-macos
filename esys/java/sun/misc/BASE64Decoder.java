package sun.misc;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

/** Java 8 had this class and Java 9 dropped it; PsdZ in E-Sys 3.30-3.38 still calls it. */
public class BASE64Decoder {
    public byte[] decodeBuffer(String text) throws IOException {
        return decode(text.getBytes(StandardCharsets.ISO_8859_1));
    }

    public byte[] decodeBuffer(InputStream in) throws IOException {
        return decode(in.readAllBytes());
    }

    private static byte[] decode(byte[] text) throws IOException {
        try {
            return Base64.getMimeDecoder().decode(text);    // skips line breaks, like the old one
        } catch (IllegalArgumentException e) {
            throw new IOException(e.getMessage(), e);
        }
    }
}
