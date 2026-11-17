package io.conduit.common;

import java.math.BigInteger;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The two Ruby string-to-integer conversions the legacy code relies on. */
public final class RubyInteger {

    private static final BigInteger MIN = BigInteger.valueOf(Long.MIN_VALUE);
    private static final BigInteger MAX = BigInteger.valueOf(Long.MAX_VALUE);

    /** {@code String#to_i}: leading whitespace, a sign, then digits (single underscores between them). */
    private static final Pattern TO_I = Pattern.compile("^\\s*([+-]?)(\\d+(?:_\\d+)*)");

    /** {@code Kernel#Integer(string)}: the whole string, with an optional radix prefix. */
    private static final Pattern STRICT = Pattern.compile("^\\s*([+-]?)(?:"
            + "0[xX]([0-9a-fA-F]+(?:_[0-9a-fA-F]+)*)"
            + "|0[bB]([01]+(?:_[01]+)*)"
            + "|0[oO_]?([0-7]+(?:_[0-7]+)*)"
            + "|0[dD](\\d+(?:_\\d+)*)"
            + "|([1-9]\\d*(?:_\\d+)*|0))\\s*$");

    private RubyInteger() {
    }

    /**
     * {@code value.to_i} as ActiveModel's integer type casts a string: never fails, 0 when there
     * are no leading digits. Empty when the result does not fit a 64-bit integer.
     */
    public static Optional<Long> toI(String value) {
        if (value == null) {
            return Optional.empty();
        }
        Matcher m = TO_I.matcher(value);
        if (!m.find()) {
            return Optional.of(0L);
        }
        return fit(new BigInteger(m.group(1) + m.group(2).replace("_", "")));
    }

    /**
     * {@code Integer(value)}: empty when Ruby raises ArgumentError (not an integer literal) or the
     * result does not fit a 64-bit integer.
     */
    public static Optional<Long> strict(String value) {
        if (value == null) {
            return Optional.empty();
        }
        Matcher m = STRICT.matcher(value);
        if (!m.matches()) {
            return Optional.empty();
        }
        String sign = m.group(1);
        int[] radix = {16, 2, 8, 10, 10};
        for (int g = 2; g <= 6; g++) {
            if (m.group(g) != null) {
                return fit(new BigInteger(sign + m.group(g).replace("_", ""), radix[g - 2]));
            }
        }
        return Optional.empty();
    }

    private static Optional<Long> fit(BigInteger n) {
        return n.compareTo(MIN) < 0 || n.compareTo(MAX) > 0 ? Optional.empty() : Optional.of(n.longValue());
    }
}
