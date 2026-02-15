"""
Скрипт заполнения тестовыми данными.

Запуск: python -m scripts.seed_data

Создаёт:
- Тестового админа
- 2 фирмы (декларант + сертификатчик)
- По 3 сотрудника в каждой
- Партнёрство между фирмами
- Тестовых клиентов
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import date, datetime, timedelta
from app.database import SessionLocal, engine, Base
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.client import Client
from app.models.declaration import Declaration, DeclarationVehicle
from app.models.partnership import Partnership
from app.utils.security import hash_password


def seed():
    """Заполнение базы тестовыми данными"""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    print("🌱 Начинаем заполнение тестовыми данными...")

    # ─── Админ ───
    admin = db.query(User).filter(User.is_admin == True).first()
    if not admin:
        admin = User(
            full_name="Админ Системы",
            email="admin@crm.com",
            phone="+998901234567",
            activity_type="declarant",
            password_hash=hash_password("admin123"),
            is_active=True,
            is_admin=True
        )
        db.add(admin)
        db.flush()
        print("  ✅ Админ создан (admin@crm.com / admin123)")

    # ─── Фирма декларантов ───
    decl_company = db.query(Company).filter(Company.inn == "123456789").first()
    if not decl_company:
        decl_company = Company(
            name="ООО ДЕКЛАРАНТ ПЛЮС",
            inn="123456789",
            activity_type="declarant",
            is_active=True
        )
        db.add(decl_company)
        db.flush()
        print("  ✅ Фирма декларантов создана")

    # Сотрудники декларантов
    decl_users_data = [
        ("Иванов Иван", "ivan@decl.com", "+998901111111", "director"),
        ("Петрова Анна", "anna@decl.com", "+998902222222", "senior"),
        ("Сидоров Олег", "oleg@decl.com", "+998903333333", "employee"),
    ]
    decl_users = []
    for name, email, phone, role in decl_users_data:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                full_name=name,
                email=email,
                phone=phone,
                activity_type="declarant",
                password_hash=hash_password("test123"),
                is_active=True
            )
            db.add(user)
            db.flush()

            member = CompanyMember(
                user_id=user.id,
                company_id=decl_company.id,
                role=role,
                is_active=True
            )
            db.add(member)
            print(f"  ✅ {name} ({role}) — {email} / test123")
        decl_users.append(user)

    # ─── Фирма сертификатчиков ───
    cert_company = db.query(Company).filter(Company.inn == "987654321").first()
    if not cert_company:
        cert_company = Company(
            name="ООО СЕРТИФИКАТ СЕРВИС",
            inn="987654321",
            activity_type="certification",
            is_active=True
        )
        db.add(cert_company)
        db.flush()
        print("  ✅ Фирма сертификатчиков создана")

    # Сотрудники сертификатчиков
    cert_users_data = [
        ("Козлова Мария", "maria@cert.com", "+998904444444", "director"),
        ("Алексеев Дмитрий", "dmitry@cert.com", "+998905555555", "senior"),
        ("Новикова Елена", "elena@cert.com", "+998906666666", "employee"),
    ]
    cert_users = []
    for name, email, phone, role in cert_users_data:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                full_name=name,
                email=email,
                phone=phone,
                activity_type="certification",
                password_hash=hash_password("test123"),
                is_active=True
            )
            db.add(user)
            db.flush()

            member = CompanyMember(
                user_id=user.id,
                company_id=cert_company.id,
                role=role,
                is_active=True
            )
            db.add(member)
            print(f"  ✅ {name} ({role}) — {email} / test123")
        cert_users.append(user)

    # ─── Партнёрство ───
    partnership = db.query(Partnership).filter(
        Partnership.requester_company_id == decl_company.id,
        Partnership.target_company_id == cert_company.id
    ).first()
    if not partnership:
        partnership = Partnership(
            requester_company_id=decl_company.id,
            target_company_id=cert_company.id,
            status="approved"
        )
        db.add(partnership)
        print("  ✅ Партнёрство между фирмами создано")

    # ─── Клиенты ───
    clients_data = [
        ("ООО Ромашка", "111222333", "Иванов П.П."),
        ("ООО Василёк", "444555666", "Петров И.И."),
        ("ООО Подсолнух", "777888999", "Сидорова А.А."),
    ]
    for cname, cinn, dname in clients_data:
        client = db.query(Client).filter(
            Client.inn == cinn,
            Client.company_id == decl_company.id
        ).first()
        if not client:
            client = Client(
                company_name=cname,
                inn=cinn,
                director_name=dname,
                access_type="public",
                company_id=decl_company.id,
                user_id=decl_users[0].id
            )
            db.add(client)
            print(f"  ✅ Клиент: {cname}")

    db.flush()

    # ─── Тестовые декларации ───
    client = db.query(Client).filter(
        Client.company_id == decl_company.id
    ).first()

    if client:
        for i in range(5):
            existing = db.query(Declaration).filter(
                Declaration.declaration_number == f"{1000000 + i}",
                Declaration.company_id == decl_company.id
            ).first()
            if not existing:
                send_dt = date.today() - timedelta(days=i * 3)
                decl = Declaration(
                    post_number=f"2600{i}",
                    send_date=send_dt,
                    declaration_number=f"{1000000 + i}",
                    display_number=f"2600{i}/{send_dt.strftime('%d.%m.%Y')}/{1000000 + i}",
                    client_id=client.id,
                    regime="ИМ/40",
                    company_id=decl_company.id,
                    user_id=decl_users[i % len(decl_users)].id
                )
                db.add(decl)
                db.flush()

                vehicle = DeclarationVehicle(
                    declaration_id=decl.id,
                    vehicle_type="30/АВТО",
                    vehicle_number=f"01A{100 + i}BB"
                )
                db.add(vehicle)
                print(f"  ✅ Декларация: {decl.display_number}")

    db.commit()

    print()
    print("=" * 50)
    print("  🎉 Тестовые данные успешно созданы!")
    print("=" * 50)
    print()
    print("  Логины для тестирования:")
    print("  ─────────────────────────")
    print("  Админ:      admin@crm.com / admin123")
    print("  Директор Д: ivan@decl.com / test123")
    print("  Директор С: maria@cert.com / test123")
    print("  Сотрудник:  oleg@decl.com / test123")
    print()

    db.close()


if __name__ == "__main__":
    seed()