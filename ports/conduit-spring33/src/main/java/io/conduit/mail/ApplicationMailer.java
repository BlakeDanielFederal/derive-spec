package io.conduit.mail;

import org.springframework.core.io.ClassPathResource;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

/**
 * Legacy {@code ApplicationMailer < ActionMailer::Base}: the base of every mailer.
 * <ul>
 *   <li>RULE-070: {@code default from: "from@example.com"} - used when neither the mailer
 *       ({@link #defaultFrom()}) nor the individual mail call sets a from address.</li>
 *   <li>RULE-071: {@code layout "mailer"} - each part is wrapped in
 *       {@code templates/layouts/mailer.html.erb} / {@code mailer.text.erb} (the legacy files).</li>
 * </ul>
 * Nothing is cached between renders (action_mailer.perform_caching = false, RULE-077).
 */
public abstract class ApplicationMailer {

    public static final String DEFAULT_FROM = "from@example.com";
    public static final String LAYOUT = "mailer";

    /** A mailer's own default sender; the base default unless a subclass overrides it. */
    protected String defaultFrom() {
        return DEFAULT_FROM;
    }

    protected String layout() {
        return LAYOUT;
    }

    /** Builds an email; {@code from} may be null to use the mailer's default. */
    protected MailMessage mail(String from, List<String> to, String subject, String html, String text) {
        return new MailMessage(from != null ? from : defaultFrom(), List.copyOf(to), subject,
                html == null ? null : wrap("html", html), text == null ? null : wrap("text", text));
    }

    private String wrap(String format, String content) {
        String template = read("templates/layouts/" + layout() + "." + format + ".erb");
        return template.replace("<%= yield %>", content);
    }

    private static String read(String path) {
        try (var in = new ClassPathResource(path).getInputStream()) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new UncheckedIOException("Missing mailer layout " + path, e);
        }
    }
}
