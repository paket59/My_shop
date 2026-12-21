from aiogram.exceptions import TelegramBadRequest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from database.base import engine
from database.models import (Users, Products, Carts, Orders, Categories, FinallyCarts)
from sqlalchemy import update, select, func, join, DECIMAL, delete


def get_session():
    return Session(engine)


def db_register_user(full_name: str, chat_id: int):
    """Регистрация пользователя в базе"""

    try:
        with get_session() as session:
            query = Users(name=full_name, telegram=chat_id)
            session.add(query)
            session.commit()
        return False
    except IntegrityError:
        return True


def db_update_user(chat_id: int, phone: str):
    """Получение телефона пользователя из базы данных"""

    with get_session() as session:
        query = update(Users).where(Users.telegram == chat_id).values(phone=phone)
        session.execute(query)
        session.commit()


def db_create_user_cart(chat_id):
    """Создание корзины пользователя после регистрации"""
    try:
        with get_session() as session:
            subquery = session.scalar(select(Users).where(Users.telegram == chat_id))
            query = Carts(user_id=subquery.id)
            session.add(query)
            session.commit()
            return True
    except IntegrityError:
        return False


def db_get_all_category():
    """Получение всех категорий"""
    with get_session() as session:
        query = select(Categories)
        return session.scalars(query).all()


def db_get_total_price(chat_id):
    """Получение финальной цены"""


def db_get_finally_price(chat_id):
    """Получение итоговой цены"""

    with get_session() as session:
        query = select(func.sum(FinallyCarts.final_price)).select_from(
            join(Carts, FinallyCarts, Carts.id == FinallyCarts.cart_id)).join(Users, Users.id == Carts.user_id).where(
            Users.telegram == chat_id)
        return session.execute(query).fetchone()[0]


def db_get_last_orders(chat_id, limit=10):
    """Получение истории заказов"""
    with get_session() as session:
        query = (
            select(Orders).
            join(Carts, Orders.cart_id == Carts.id).
            join(Users, Users.id == Carts.user_id).
            where(Users.telegram == chat_id).
            order_by(Orders.id.desc()).
            limit(limit)
        )
        return session.scalars(query).all()


def db_get_products(cateroty_id):
    '''Получение продуктов по id категории'''
    with get_session() as session:
        query = select(Products).where(Products.category.id == cateroty_id)
        return session.scalars(query).all()


def db_get_products_by_id(product_id):
    '''Получение продуктов по id'''
    with get_session() as session:
        query = select(Products).where(Products.id == product_id)
        return session.scalar(query)


def db_get_user_cart(chat_id):
    '''Получение корзины по id'''
    with get_session() as session:
        query = select(Users).join(Users).where(Users.telegram == chat_id)
        return session.scalar(query)


def db_add_or_update_item(
        cart_id: int,
        product_id: int,
        product_name: str,
        product_price: DECIMAL,
        increment: int = 0
):
    """добавляем товар или обновляем его количество."""
    try:
        with get_session() as session:
            item = (
                session.query(FinallyCarts)
                .filter_by(cart_id=cart_id, product_id=product_id)
                .first()
            )

            if item:
                if increment != 0:
                    item.quantity = max(1, item.quantity + increment)
            else:
                qty = 1 if increment <= 0 else increment
                item = FinallyCarts(
                    cart_id=cart_id,
                    product_id=product_id,
                    product_name=product_name,
                    quantity=qty,
                    final_price=0
                )
                session.add(item)

            item.final_price = item.quantity * product_price

            products_sum, total_products = session.query(
                func.coalesce(func.sum(FinallyCarts.final_price), 0),
                func.coalesce(func.sum(FinallyCarts.quantity), 0)
            ).filter(
                FinallyCarts.cart_id == cart_id
            ).one()

            session.query(Carts).filter(
                Carts.id == cart_id
            ).update({
                Carts.total_price: products_sum,
                Carts.total_products: total_products
            })

            session.commit()

            return {
                "status": "ok",
                "total_price": float(products_sum),
                "total_products": int(total_products),
                "product_quantity": item.quantity
            }

    except Exception as e:
        print(f"[db_add_or_update_item] Ошибка: {e}")
        return {"status": "error"}


def db_get_product_by_name(product_name):
    '''получаем продукт по его имени'''
    with get_session() as session:
        query = select(Products).where(Products.product_name == product_name)
        return session.scalar(query)


def db_get_cart_items(chat_id):
    '''получем данные товара из корзины'''
    with get_session() as session:
        items = (
            session.query(FinallyCarts)
            .join(Carts, FinallyCarts.cart_id == Carts.id)
            .join(Users, Users.id == Carts.user_id)
            .filter(Users.telegram == chat_id)
            .all()
        )
        result = []
        for item in items:
            result.append({
                'product.id': item.product_id,
                'product.name': item.product_name,
                'quantity': item.quantity,
                'final_price': float(item.final_price)
            })
        return result


def db_get_user_phone(chat_id):
    '''получаем номер телефора'''
    with get_session() as session:
        query = select(Users.phone).where(Users.telegram == chat_id)
        return session.scalar(query).fetchone()


def db_save_order_history(chat_id):
    '''сохраняем историю заказов'''
    cart = db_get_user_cart(chat_id)
    if not cart:
        return
    with get_session() as session:
        final_items = session.query(FinallyCarts).filter_by(cart_id=cart.id).all()
        for item in final_items:
            session.add(
                Orders(
                    cart_id=cart.id,
                    product_name=item.product_name,
                    quantity=item.quantity,
                    final_price=item.final_price
                )
            )
        session.commit()


def db_clear_final_cart(chat_id):
    '''чистим корзину после покупки'''
    cart = db_get_user_cart(chat_id)
    if not cart:
        return
    with get_session() as session:
        query = delete(FinallyCarts).where(FinallyCarts.cart_id == cart.id)
        session.execute(query)
        session.commit()


def db_get_product_for_delete(chat_id):
    '''Удаляем товары из корзины'''
    with(get_session() as session):
        query = (
            select(FinallyCarts.id, FinallyCarts.product_name)
            .join(Carts, FinallyCarts.cart_id == Carts.id)
            .join(Users, Carts.user_id == Users.id)
            .where(Users.telegram == chat_id))
        return session.execute(query).fetchall()


def db_increase_product_quantity(finally_cart_id):
    '''Увеличение кол-ва товаров в корзине'''
    with get_session() as session:
        item = session.execute(select(FinallyCarts).where(FinallyCarts.id == finally_cart_id)).scalar_one_or_none()
        if not item:
            return False
        product = session.execute(
            select(Products).where(Products.product_name == item.product_name)).scalar_one_or_none()
        if not product:
            return False

        item.quantity += 1
        item.final_price = float(product.price) * item.quantity
        session.commit()
        return True


def db_decrease_product_quantity(finally_cart_id):
    '''Уменьшение кол-ва товаров в корзине'''
    with get_session() as session:
        item = session.execute(select(FinallyCarts).where(FinallyCarts.id == finally_cart_id)).scalar_one_or_none()
        if not item:
            return False
        product = session.execute(
            select(Products).where(Products.product_name == item.product_name)).scalar_one_or_none()
        if not product:
            return False

        item.quantity -= 1
        if item.quantity <= 0:
            session.delete(item)
        else:
            item.final_price = float(product.price) * item.quantity
        session.commit()
        return True


def db_update_user_language(telegram_id, new_language):
    '''обновление языка у пользователя в БД'''
    with get_session() as session:
        session.execute(
            update(Users).where(Users.telegram == telegram_id).values(language=new_language)
        )
        session.commit()


def db_delete_user_by_telegram_id(telegram_id):
    '''удаление пользователя'''
    try:
        with get_session() as session:
            user = session.scalar(select(Users).where(Users.telegram == telegram_id))
            if not user:
                return False
            cart = session.scalar(select(Carts).where(Carts.user_id == user.id))
            if cart:
                session.execute(delete(Orders).where(Orders.cart_id == cart.id))
                session.execute(delete(FinallyCarts).where(FinallyCarts.id == cart.id))
                session.execute(delete(Carts).where(Carts.id == cart.id))
            session.execute(delete(Users).where(Users.id == user.id))
            session.commit()
            return True
    except TelegramBadRequest:
        pass
