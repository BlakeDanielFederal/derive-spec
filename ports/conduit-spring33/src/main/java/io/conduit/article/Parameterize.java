package io.conduit.article;

import java.text.Normalizer;
import java.util.HashMap;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * Rails {@code String#parameterize} (ActiveSupport 7.0.4 with i18n 1.12.0 defaults), the slug
 * rule of legacy {@code Article#generate_slug} (RULE-001):
 * <ol>
 *   <li>NFC-normalize, then transliterate every non-ASCII character with I18n's default
 *       approximation table ({@code "Straße"} becomes {@code "Strasse"}); a character with no
 *       approximation becomes {@code "?"};</li>
 *   <li>replace each run of characters other than {@code [a-z0-9\-_]} (case-insensitive) with
 *       {@code "-"};</li>
 *   <li>collapse repeated {@code "-"}, drop one leading and one trailing {@code "-"};</li>
 *   <li>downcase.</li>
 * </ol>
 * A title made only of symbols gives an empty slug (design open question, kept).
 */
public final class Parameterize {

    /** I18n::Backend::Transliterator::HashTransliterator::DEFAULT_APPROXIMATIONS, in order. */
    private static final String FROM = "\u00c0\u00c1\u00c2\u00c3\u00c4\u00c5\u00c6\u00c7\u00c8\u00c9\u00ca\u00cb\u00cc\u00cd\u00ce\u00cf\u00d0\u00d1\u00d2\u00d3\u00d4\u00d5\u00d6\u00d7\u00d8\u00d9\u00da\u00db\u00dc\u00dd\u00de\u00df\u00e0\u00e1\u00e2\u00e3\u00e4\u00e5\u00e6\u00e7\u00e8\u00e9\u00ea\u00eb\u00ec\u00ed\u00ee\u00ef\u00f0\u00f1\u00f2\u00f3\u00f4\u00f5\u00f6\u00f8\u00f9\u00fa\u00fb\u00fc\u00fd\u00fe\u00ff\u0100\u0101\u0102\u0103\u0104\u0105\u0106\u0107\u0108\u0109\u010a\u010b\u010c\u010d\u010e\u010f\u0110\u0111\u0112\u0113\u0114\u0115\u0116\u0117\u0118\u0119\u011a\u011b\u011c\u011d\u011e\u011f\u0120\u0121\u0122\u0123\u0124\u0125\u0126\u0127\u0128\u0129\u012a\u012b\u012c\u012d\u012e\u012f\u0130\u0131\u0132\u0133\u0134\u0135\u0136\u0137\u0138\u0139\u013a\u013b\u013c\u013d\u013e\u013f\u0140\u0141\u0142\u0143\u0144\u0145\u0146\u0147\u0148\u0149\u014a\u014b\u014c\u014d\u014e\u014f\u0150\u0151\u0152\u0153\u0154\u0155\u0156\u0157\u0158\u0159\u015a\u015b\u015c\u015d\u015e\u015f\u0160\u0161\u0162\u0163\u0164\u0165\u0166\u0167\u0168\u0169\u016a\u016b\u016c\u016d\u016e\u016f\u0170\u0171\u0172\u0173\u0174\u0175\u0176\u0177\u0178\u0179\u017a\u017b\u017c\u017d\u017e";
    private static final String[] TO = "A,A,A,A,A,A,AE,C,E,E,E,E,I,I,I,I,D,N,O,O,O,O,O,x,O,U,U,U,U,Y,Th,ss,a,a,a,a,a,a,ae,c,e,e,e,e,i,i,i,i,d,n,o,o,o,o,o,o,u,u,u,u,y,th,y,A,a,A,a,A,a,C,c,C,c,C,c,C,c,D,d,D,d,E,e,E,e,E,e,E,e,E,e,G,g,G,g,G,g,G,g,H,h,H,h,I,i,I,i,I,i,I,i,I,i,IJ,ij,J,j,K,k,k,L,l,L,l,L,l,L,l,L,l,N,n,N,n,N,n,\'n,NG,ng,O,o,O,o,O,o,OE,oe,R,r,R,r,R,r,S,s,S,s,S,s,S,s,T,t,T,t,T,t,U,u,U,u,U,u,U,u,U,u,U,u,W,w,Y,y,Y,Z,z,Z,z,Z,z".split(",", -1);
    private static final Map<Integer, String> APPROXIMATIONS = new HashMap<>();

    static {
        for (int i = 0; i < FROM.length(); i++) {
            APPROXIMATIONS.put((int) FROM.charAt(i), TO[i]);
        }
    }

    private static final Pattern SEPARATORS = Pattern.compile("[^a-z0-9\\-_]+", Pattern.CASE_INSENSITIVE);
    private static final Pattern DUPLICATE_SEPARATOR = Pattern.compile("-{2,}");
    private static final Pattern LEADING_TRAILING_SEPARATOR = Pattern.compile("^-|-$");

    private Parameterize() {
    }

    public static String of(String title) {
        String s = transliterate(Normalizer.normalize(title, Normalizer.Form.NFC));
        s = SEPARATORS.matcher(s).replaceAll("-");
        s = DUPLICATE_SEPARATOR.matcher(s).replaceAll("-");
        s = LEADING_TRAILING_SEPARATOR.matcher(s).replaceAll("");
        return s.toLowerCase(java.util.Locale.ROOT);
    }

    /** {@code I18n.transliterate}: each non-ASCII code point to its approximation, or {@code "?"}. */
    static String transliterate(String s) {
        StringBuilder out = new StringBuilder(s.length());
        s.codePoints().forEach(cp -> {
            if (cp < 0x80) {
                out.appendCodePoint(cp);
            } else {
                out.append(APPROXIMATIONS.getOrDefault(cp, "?"));
            }
        });
        return out.toString();
    }
}
