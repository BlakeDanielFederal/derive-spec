package io.conduit.mail;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.support.StaticListableBeanFactory;
import org.springframework.mail.MailException;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.mail.javamail.JavaMailSenderImpl;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** RULE-075 contrast: raise_delivery_errors false swallows a failed SMTP delivery; true raises it. */
class MailDeliveryTest {

    private static MailDelivery smtp(boolean raise) {
        JavaMailSenderImpl sender = new JavaMailSenderImpl();
        sender.setHost("127.0.0.1");
        sender.setPort(1); // nothing listens: the delivery fails
        StaticListableBeanFactory beans = new StaticListableBeanFactory();
        beans.addBean("sender", sender);
        return new MailDelivery("smtp", raise, beans.getBeanProvider(JavaMailSender.class));
    }

    private static final MailMessage MAIL =
            new MailMessage("from@example.com", List.of("to@example.com"), "s", "<p>x</p>", "x");

    // RULE-075 Mail delivery fails (development)
    @Test
    void failureIgnoredWhenNotRaising() {
        assertThatCode(() -> smtp(false).deliver(MAIL)).doesNotThrowAnyException();
    }

    @Test
    void failureRaisedByDefault() {
        assertThatThrownBy(() -> smtp(true).deliver(MAIL)).isInstanceOf(MailException.class);
    }
}
