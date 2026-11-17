package io.conduit.mail;

import java.util.List;

/** A built email: headers plus the HTML and plain-text parts, each already wrapped in the layout. */
public record MailMessage(String from, List<String> to, String subject, String htmlBody, String textBody) {
}
