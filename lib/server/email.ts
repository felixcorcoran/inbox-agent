import "server-only";

interface Email {
  to: string;
  subject: string;
  text: string;
}

/**
 * Sends a transactional email through Resend's HTTP API.
 *
 * Without RESEND_API_KEY (local development, tests) the email is printed to
 * the server log instead, so links can still be followed by hand.
 */
export async function sendEmail({ to, subject, text }: Email): Promise<void> {
  const apiKey = process.env.RESEND_API_KEY;
  if (!apiKey) {
    console.info(
      `[email not sent: RESEND_API_KEY is not set]\nTo: ${to}\nSubject: ${subject}\n\n${text}`,
    );
    return;
  }

  const response = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      from: process.env.EMAIL_FROM ?? "inbox-agent <onboarding@resend.dev>",
      to,
      subject,
      text,
    }),
    signal: AbortSignal.timeout(10_000),
  });

  if (!response.ok) {
    // The body names the problem (unverified domain, quota) without the key.
    throw new Error(
      `Resend refused the email: ${response.status} ${await response.text()}`,
    );
  }
}
