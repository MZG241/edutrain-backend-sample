import asyncio
from getpass import getpass

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models.user import User


async def create_admin(full_name: str, email: str, password: str) -> None:
    full_name = full_name.strip()
    email = email.strip().lower()
    if not full_name or not email:
        raise ValueError("Le nom et l’adresse e-mail sont requis.")
    if len(password) < 6:
        raise ValueError("Le mot de passe doit contenir au moins 6 caractères.")

    async with AsyncSessionLocal() as session:
        existing = await session.scalar(select(User).where(User.email == email))
        if existing:
            raise ValueError("Un compte utilise déjà cette adresse e-mail.")
        session.add(User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            is_active=True,
        ))
        await session.commit()


async def main() -> None:
    full_name = input("Nom de l’administrateur : ")
    email = input("Adresse e-mail : ")
    password = getpass("Mot de passe (6 caractères minimum) : ")
    confirmation = getpass("Confirmer le mot de passe : ")
    if password != confirmation:
        raise SystemExit("La confirmation du mot de passe est incorrecte.")
    try:
        await create_admin(full_name, email, password)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print("Compte administrateur créé. Connectez-vous depuis l’espace centre.")


if __name__ == "__main__":
    asyncio.run(main())
