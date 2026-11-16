package io.conduit.mail;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-070 default sender, RULE-071 shared "mailer" layout. */
class ApplicationMailerTest {

    /** A mailer that inherits the base defaults. */
    static class WelcomeMailer extends ApplicationMailer {
        MailMessage welcome(String to) {
            return mail(null, List.of(to), "Welcome", "<p>Welcome aboard</p>", "Welcome aboard");
        }

        MailMessage welcomeFrom(String from, String to) {
            return mail(from, List.of(to), "Welcome", "<p>Welcome aboard</p>", "Welcome aboard");
        }
    }

    /** A mailer that sets its own default sender. */
    static class SupportMailer extends ApplicationMailer {
        @Override
        protected String defaultFrom() {
            return "support@conduit.example";
        }

        MailMessage reply(String to) {
            return mail(null, List.of(to), "Re: help", null, "We are on it");
        }
    }

    // RULE-070 Mailer without its own sender
    @Test
    void defaultSender() {
        assertThat(new WelcomeMailer().welcome("jane@example.com").from()).isEqualTo("from@example.com");
    }

    // RULE-070 Sender overridden (by the mailer, and by the individual mail call)
    @Test
    void senderOverridden() {
        assertThat(new SupportMailer().reply("jane@example.com").from()).isEqualTo("support@conduit.example");
        assertThat(new WelcomeMailer().welcomeFrom("ceo@conduit.example", "jane@example.com").from())
                .isEqualTo("ceo@conduit.example");
    }

    // RULE-071 Email body rendered with shared layout
    @Test
    void bodyWrappedInMailerLayout() {
        MailMessage mail = new WelcomeMailer().welcome("jane@example.com");
        assertThat(mail.htmlBody()).isEqualTo("""
                <!DOCTYPE html>
                <html>
                  <head>
                    <meta http-equiv="Content-Type" content="text/html; charset=utf-8" />
                    <style>
                      /* Email styles need to be inline */
                    </style>
                  </head>

                  <body>
                    <p>Welcome aboard</p>
                  </body>
                </html>
                """);
        assertThat(mail.textBody()).isEqualTo("Welcome aboard\n");
    }
}
