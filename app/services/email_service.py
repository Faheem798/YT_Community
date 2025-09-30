# app/services/email_service.py
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Optional
import asyncio
from concurrent.futures import ThreadPoolExecutor

from app.core.config import settings

class EmailService:
    def __init__(self):
        self.smtp_server = settings.SMTP_SERVER
        self.smtp_port = settings.SMTP_PORT
        self.login = settings.SMTP_LOGIN
        self.password = settings.SMTP_PASSWORD
        self.executor = ThreadPoolExecutor(max_workers=3)
    
    def _send_email_sync(self, to_email: str, subject: str, html_content: str, text_content: Optional[str] = None):
        """Synchronous email sending"""
        try:
            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = self.login
            message["To"] = to_email
            
            # Add text part
            if text_content:
                text_part = MIMEText(text_content, "plain")
                message.attach(text_part)
            
            # Add HTML part
            html_part = MIMEText(html_content, "html")
            message.attach(html_part)
            
            # Create secure connection and send email
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls(context=context)
                server.login(self.login, self.password)
                server.sendmail(self.login, to_email, message.as_string())
            
            return True
            
        except Exception as e:
            print(f"Error sending email: {e}")
            return False
    
    async def send_email(self, to_email: str, subject: str, html_content: str, text_content: Optional[str] = None):
        """Asynchronous email sending"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor, 
            self._send_email_sync, 
            to_email, 
            subject, 
            html_content, 
            text_content
        )

# Email templates
email_service = EmailService()

async def send_verification_email(email: str, token: str):
    """Send email verification email"""
    subject = "Verify Your Email - YouTube Community Platform"
    
    # In production, this would be your domain
    verification_link = f"http://localhost:8000/api/v1/auth/verify-email/{token}"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; background-color: #f4f4f4; }}
            .container {{ max-width: 600px; margin: 0 auto; background-color: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
            .header {{ text-align: center; color: #333; margin-bottom: 30px; }}
            .button {{ display: inline-block; padding: 12px 30px; background-color: #ff0000; color: white; text-decoration: none; border-radius: 5px; font-weight: bold; }}
            .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; color: #666; font-size: 12px; text-align: center; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>Welcome to YouTube Community Platform!</h1>
            </div>
            
            <p>Thank you for joining our community! To complete your registration, please verify your email address by clicking the button below:</p>
            
            <div style="text-align: center; margin: 30px 0;">
                <a href="{verification_link}" class="button">Verify Email Address</a>
            </div>
            
            <p>If the button doesn't work, copy and paste this link into your browser:</p>
            <p style="word-break: break-all; color: #666;">{verification_link}</p>
            
            <p>This verification link will expire in 24 hours for security reasons.</p>
            
            <div class="footer">
                <p>If you didn't create an account with us, please ignore this email.</p>
                <p>© 2025 YouTube Community Platform. All rights reserved.</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""
    Welcome to YouTube Community Platform!
    
    Thank you for joining our community! To complete your registration, please verify your email address by visiting this link:
    
    {verification_link}
    
    This verification link will expire in 24 hours for security reasons.
    
    If you didn't create an account with us, please ignore this email.
    
    © 2025 YouTube Community Platform. All rights reserved.
    """
    
    return await email_service.send_email(email, subject, html_content, text_content)

async def send_password_reset_email(email: str, token: str, username: str):
    """Send password reset email"""
    subject = "Reset Your Password - YouTube Community Platform"
    
    reset_link = f"http://localhost:3000/reset-password/{token}"  # Frontend URL
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; background-color: #f4f4f4; }}
            .container {{ max-width: 600px; margin: 0 auto; background-color: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
            .header {{ text-align: center; color: #333; margin-bottom: 30px; }}
            .button {{ display: inline-block; padding: 12px 30px; background-color: #ff0000; color: white; text-decoration: none; border-radius: 5px; font-weight: bold; }}
            .warning {{ background-color: #fff3cd; padding: 15px; border-radius: 5px; border-left: 4px solid #ffc107; margin: 20px 0; }}
            .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; color: #666; font-size: 12px; text-align: center; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>Password Reset Request</h1>
            </div>
            
            <p>Hello {username},</p>
            
            <p>We received a request to reset your password for your YouTube Community Platform account. If you made this request, click the button below to reset your password:</p>
            
            <div style="text-align: center; margin: 30px 0;">
                <a href="{reset_link}" class="button">Reset Password</a>
            </div>
            
            <p>If the button doesn't work, copy and paste this link into your browser:</p>
            <p style="word-break: break-all; color: #666;">{reset_link}</p>
            
            <div class="warning">
                <strong>Security Notice:</strong> This password reset link will expire in 1 hour for security reasons.
            </div>
            
            <p>If you didn't request a password reset, please ignore this email. Your password will remain unchanged.</p>
            
            <div class="footer">
                <p>For security reasons, never share this email with anyone.</p>
                <p>© 2025 YouTube Community Platform. All rights reserved.</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""
    Password Reset Request
    
    Hello {username},
    
    We received a request to reset your password for your YouTube Community Platform account.
    
    Reset your password by visiting this link: {reset_link}
    
    This link will expire in 1 hour for security reasons.
    
    If you didn't request a password reset, please ignore this email.
    
    © 2025 YouTube Community Platform. All rights reserved.
    """
    
    return await email_service.send_email(email, subject, html_content, text_content)

async def send_account_suspension_email(email: str, username: str, reason: str, duration: str = "indefinite"):
    """Send account suspension notification email"""
    subject = "Account Suspension Notice - YouTube Community Platform"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; background-color: #f4f4f4; }}
            .container {{ max-width: 600px; margin: 0 auto; background-color: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
            .header {{ text-align: center; color: #dc3545; margin-bottom: 30px; }}
            .alert {{ background-color: #f8d7da; padding: 15px; border-radius: 5px; border-left: 4px solid #dc3545; margin: 20px 0; color: #721c24; }}
            .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; color: #666; font-size: 12px; text-align: center; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>Account Suspension Notice</h1>
            </div>
            
            <p>Hello {username},</p>
            
            <div class="alert">
                <strong>Your account has been suspended.</strong>
            </div>
            
            <p><strong>Reason:</strong> {reason}</p>
            <p><strong>Duration:</strong> {duration}</p>
            
            <p>During this suspension period, you will not be able to:</p>
            <ul>
                <li>Submit new videos</li>
                <li>Earn points from video interactions</li>
                <li>Access certain platform features</li>
                <li>Send messages to other users</li>
            </ul>
            
            <p>If you believe this suspension was made in error, please contact our support team with details about your situation.</p>
            
            <div class="footer">
                <p>© 2025 YouTube Community Platform. All rights reserved.</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    text_content = f"""
    Account Suspension Notice
    
    Hello {username},
    
    Your account has been suspended.
    
    Reason: {reason}
    Duration: {duration}
    
    During this suspension period, you will not be able to submit new videos, earn points, or access certain platform features.
    
    If you believe this suspension was made in error, please contact our support team.
    
    © 2025 YouTube Community Platform. All rights reserved.
    """
    
    return await email_service.send_email(email, subject, html_content, text_content)