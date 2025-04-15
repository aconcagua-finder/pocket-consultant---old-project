server {
    listen 80;
    server_name dev.pocket-consultant.com;

    # Redirect HTTP to HTTPS
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name dev.pocket-consultant.com;

    # SSL configuration
    ssl_certificate /etc/letsencrypt/live/dev.pocket-consultant.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/dev.pocket-consultant.com/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # Proxy settings
    location / {
        proxy_pass http://app:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}