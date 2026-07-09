import smtplib
from email.message import EmailMessage
from app.config import settings

def send_invite_email(to_email: str, name: str, invite_token: str):
    """
    Sends an invitation email using SMTP.
    If SMTP_HOST is not configured, logs a warning and does not send.
    """
    if not settings.SMTP_HOST:
        print(f"\n[WARNING] SMTP_HOST not configured. Cannot send email to {to_email}")
        return False
        
    invite_link = f"{settings.FRONTEND_URL}/register?token={invite_token}"
    
    msg = EmailMessage()
    msg['Subject'] = "You've been invited to VitalCore"
    msg['From'] = settings.SMTP_FROM_EMAIL
    msg['To'] = to_email
    
    # HTML Content
    html_content = f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #333; line-height: 1.6; max-width: 600px; margin: 0 auto; padding: 20px;">
        <h2 style="color: #2563eb;">Welcome to VitalCore!</h2>
        <p>Hi {name},</p>
        <p>You have been invited to join the VitalCore ECG Annotation Platform.</p>
        <p>Please click the button below to set your password and complete your registration. This link will expire in 48 hours.</p>
        <div style="text-align: center; margin: 30px 0;">
          <a href="{invite_link}" style="background-color: #2563eb; color: white; padding: 12px 24px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">Set Password & Register</a>
        </div>
        <p>If the button doesn't work, copy and paste this link into your browser:</p>
        <p style="word-break: break-all; color: #666; font-size: 14px;">{invite_link}</p>
        <br>
        <p>Best regards,<br>The VitalCore Team</p>
      </body>
    </html>
    """
    msg.set_content(html_content, subtype='html')
    
    try:
        # Connect to SMTP server
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.starttls()  # Secure the connection
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
            print(f"[INFO] Successfully sent invitation email to {to_email}")
            return True
    except Exception as e:
        print(f"[ERROR] Failed to send email to {to_email}: {str(e)}")
        return False
