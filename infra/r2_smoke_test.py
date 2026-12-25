#!/usr/bin/env python3
"""Test rapide de connexion Cloudflare R2 (compatible S3) sans exposer les clés.

Variables attendues dans l'environnement :
  R2_ACCOUNT_ID
  R2_ACCESS_KEY_ID
  R2_SECRET_ACCESS_KEY
  R2_BUCKET
  R2_PUBLIC_BASE_URL  (optionnel, ex: https://media.ton-domaine.bf)
"""
import os
import sys
import datetime


def main():
    required = ["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"]
    missing = [k for k in required if not os.environ.get(k, "").strip()]
    if missing:
        print("ERREUR: variables manquantes:", ", ".join(missing))
        sys.exit(1)

    try:
        import boto3
    except ImportError:
        print("ERREUR: boto3 n'est pas installé. Installer via: pip install boto3")
        sys.exit(1)

    account_id = os.environ["R2_ACCOUNT_ID"].strip()
    bucket = os.environ["R2_BUCKET"].strip()
    endpoint = f"https://{account_id}.r2.cloudflarestorage.com"

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"].strip(),
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"].strip(),
        region_name="auto",
    )

    key = f"healthcheck/ping_{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d_%H%M%S')}.txt"
    payload = b"baobab-r2-ok"

    client.put_object(Bucket=bucket, Key=key, Body=payload, ContentType="text/plain")
    obj = client.get_object(Bucket=bucket, Key=key)
    data = obj["Body"].read()
    client.delete_object(Bucket=bucket, Key=key)

    if data != payload:
        print("ERREUR: contenu lu différent du contenu écrit.")
        sys.exit(1)

    print(f"OK: Cloudflare R2 bucket '{bucket}' accessible (upload/lecture/suppression vérifiés).")
    pub = os.environ.get("R2_PUBLIC_BASE_URL", "").strip()
    if pub:
        print(f"URL publique configurée: {pub}")


if __name__ == "__main__":
    main()
