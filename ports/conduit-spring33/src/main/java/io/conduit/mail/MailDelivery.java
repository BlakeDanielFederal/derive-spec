package io.conduit.mail;

import jakarta.mail.MessagingException;
import jakarta.mail.internet.MimeMessage;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.mail.MailException;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.mail.javamail.MimeMessageHelper;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

/**
 * ActionMailer delivery as each environment configures it:
 * <ul>
 *   <li>{@code delivery-method: smtp} (production, development): sent through the SMTP server;</li>
 *   <li>{@code delivery-method: test} (test, RULE-063): appended to {@link #deliveries()} and
 *       never sent anywhere;</li>
 *   <li>{@code raise-delivery-errors: false} (development, RULE-075): a failed delivery is logged
 *       and swallowed instead of raised.</li>
 * </ul>
 */
@Component
public class MailDelivery {

    private static final Logger log = LoggerFactory.getLogger(MailDelivery.class);

    private final String method;
    private final boolean raiseDeliveryErrors;
    private final ObjectProvider<JavaMailSender> sender;
    private final List<MailMessage> deliveries = new CopyOnWriteArrayList<>();

    public MailDelivery(@Value("${conduit.mailer.delivery-method:smtp}") String method,
                        @Value("${conduit.mailer.raise-delivery-errors:true}") boolean raiseDeliveryErrors,
                        ObjectProvider<JavaMailSender> sender) {
        this.method = method;
        this.raiseDeliveryErrors = raiseDeliveryErrors;
        this.sender = sender;
    }

    /** Legacy {@code ActionMailer::Base.deliveries}. */
    public List<MailMessage> deliveries() {
        return deliveries;
    }

    public String method() {
        return method;
    }

    public void deliver(MailMessage mail) {
        try {
            switch (method) {
                case "test" -> deliveries.add(mail);
                case "smtp" -> send(mail);
                default -> throw new IllegalStateException("Unknown delivery method " + method);
            }
        } catch (MailException | MessagingException | IllegalStateException e) {
            if (raiseDeliveryErrors) {
                throw e instanceof RuntimeException r ? r : new MailDeliveryException(e);
            }
            log.warn("Mail delivery failed (raise_delivery_errors = false): {}", e.toString());
        }
    }

    private void send(MailMessage mail) throws MessagingException {
        JavaMailSender smtp = sender.getIfAvailable();
        if (smtp == null) {
            throw new IllegalStateException("No SMTP server configured (spring.mail.host)");
        }
        MimeMessage message = smtp.createMimeMessage();
        boolean multipart = mail.htmlBody() != null && mail.textBody() != null;
        MimeMessageHelper helper = new MimeMessageHelper(message, multipart, "UTF-8");
        helper.setFrom(mail.from());
        helper.setTo(mail.to().toArray(String[]::new));
        helper.setSubject(mail.subject());
        if (multipart) {
            helper.setText(mail.textBody(), mail.htmlBody());
        } else if (mail.htmlBody() != null) {
            helper.setText(mail.htmlBody(), true);
        } else {
            helper.setText(mail.textBody() == null ? "" : mail.textBody(), false);
        }
        smtp.send(message);
    }

    public static class MailDeliveryException extends RuntimeException {
        public MailDeliveryException(Throwable cause) {
            super(cause);
        }
    }
}
