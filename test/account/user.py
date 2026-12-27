import unittest
from unittest.mock import Mock

from account import IUserStorage, User
from book import BookDescription, IReviewStorage, ModerationStatus, Review
from book.i_wish_list_storage import IWishListStorage
from book.wish_list import WishList
from order import Cart, ICartStorage
from support.i_support_request_storage import ISupportRequestStorage
from support.support_request import SupportRequest


class UserTest(unittest.TestCase):
    def test_id_is_read_only(self):
        user = User(name="Лея", id=17)
        with self.assertRaises(AttributeError):
            user.id = 42

    def test_cart_defaults_to_none(self):
        self.assertIsNone(User("Лея", 17).cart)

    def test_cart_keeps_same_owner_reference(self):
        cart = Cart(17, storage=Mock(spec=ICartStorage))
        user = User("Лея", 17, cart=cart)
        self.assertIs(user.cart, cart)

    def test_cart_reference_does_not_load_items(self):
        storage = Mock(spec=ICartStorage)
        cart = Cart(17, storage=storage, items=None)
        user = User("Лея", 17, cart=cart)
        self.assertIs(user.cart, cart)
        storage.get_cart.assert_not_called()

    def test_cart_property_is_read_only(self):
        user = User("Лея", 17)
        with self.assertRaises(AttributeError):
            user.cart = Cart(17, storage=Mock(spec=ICartStorage))

    def test_constructor_rejects_cart_from_another_owner(self):
        cart = Cart(18, storage=Mock(spec=ICartStorage))
        with self.assertRaises(ValueError):
            User("Лея", 17, cart=cart)

    def test_password_hash_defaults_to_none(self):
        self.assertIsNone(User(name="Лея", id=17).password_hash)

    def test_name_and_password_hash_can_be_changed(self):
        user = User(name="Лея", id=17, password_hash="old")
        user.name = "Рей"
        user.password_hash = "new"
        self.assertEqual((user.id, user.name, user.password_hash), (17, "Рей", "new"))

    def test_remove_delegates_to_storage(self):
        storage = Mock(spec=IUserStorage)
        user = User(name="Лея", id=17, storage=storage)
        user.remove()
        storage.remove.assert_called_once_with(user)

    def test_add_review_appends_one_new_review_owned_by_user(self):
        previous = Review(9, "Первый", 4, 17, ModerationStatus.ACCEPTED)
        user = User("Лея", 17, reviews=(previous,))
        self.assertTrue(user.add_review("  Текст  ", 5, BookDescription(7, 42)))
        first, review = user.get_reviews()
        self.assertEqual(
            (first, review.id, review.user_id, review.text, review.rating, review.get_moderation_status()),
            (previous, 0, 17, "Текст", 5, ModerationStatus.NEW),
        )

    def test_invalid_reviews_never_enter_history(self):
        user = User("Лея", 17)
        for text, rating in ((" ", 5), ("Текст", 0), ("Текст", 6)):
            with self.subTest(text=text, rating=rating):
                self.assertFalse(user.add_review(text, rating, BookDescription(7, 42)))
        self.assertEqual(user.get_reviews(), ())

    def test_adding_review_does_not_load_or_replace_existing_reviews(self):
        storage = Mock(spec=IReviewStorage)
        previous = Review(9, storage=storage)
        user = User("Лея", 17, reviews=[previous])
        user.add_review("Новый", 5, BookDescription(7, 42))
        self.assertEqual([review.id for review in user.get_reviews()], [9, 0])
        storage.get_review.assert_not_called()

    def test_new_user_has_no_support_requests(self):
        self.assertEqual(User("Лея", 17).get_support_requests(), ())

    def test_get_support_requests_keeps_initial_lazy_references(self):
        storage = Mock(spec=ISupportRequestStorage)
        previous = SupportRequest(7, storage=storage)
        user = User("Лея", 17, support_requests=[previous])
        self.assertIs(user.get_support_requests()[0], previous)
        storage.get_support_request.assert_not_called()

    def test_initial_support_requests_are_copied(self):
        previous = SupportRequest(7, "Вопрос", 17)
        initial = [previous]
        user = User("Лея", 17, support_requests=initial)
        initial.clear()
        self.assertEqual(user.get_support_requests(), (previous,))

    def test_get_support_requests_returns_snapshot(self):
        user = User("Лея", 17)
        snapshot = user.get_support_requests()
        user.add_support_request("Вопрос")
        self.assertEqual(snapshot, ())
        self.assertEqual(len(user.get_support_requests()), 1)

    def test_add_support_request_trims_text_and_sets_author(self):
        user = User("Лея", 17)
        self.assertTrue(user.add_support_request("  Нужна помощь  "))
        request, = user.get_support_requests()
        self.assertEqual((request.id, request.text, request.user_id), (0, "Нужна помощь", 17))

    def test_add_support_request_preserves_existing_lazy_reference(self):
        storage = Mock(spec=ISupportRequestStorage)
        previous = SupportRequest(7, storage=storage)
        user = User("Лея", 17, support_requests=[previous])
        user.add_support_request("Новый вопрос")
        self.assertEqual([request.id for request in user.get_support_requests()], [7, 0])
        storage.get_support_request.assert_not_called()

    def test_add_support_request_rejects_empty_text(self):
        user = User("Лея", 17)
        self.assertFalse(user.add_support_request(""))
        self.assertEqual(user.get_support_requests(), ())

    def test_add_support_request_rejects_ascii_whitespace(self):
        user = User("Лея", 17)
        self.assertFalse(user.add_support_request(" \t "))
        self.assertEqual(user.get_support_requests(), ())

    def test_add_support_request_rejects_unicode_whitespace(self):
        user = User("Лея", 17)
        self.assertFalse(user.add_support_request("\u2003"))
        self.assertEqual(user.get_support_requests(), ())

    def test_add_support_request_does_not_save_immediately(self):
        user_storage = Mock(spec=IUserStorage)
        request_storage = Mock(spec=ISupportRequestStorage)
        previous = SupportRequest(7, storage=request_storage)
        user = User("Лея", 17, storage=user_storage, support_requests=[previous])
        user.add_support_request("Вопрос")
        user_storage.save.assert_not_called()
        request_storage.save.assert_not_called()

    def test_adding_support_request_leaves_reviews_and_wish_lists_intact(self):
        wish_list_storage = Mock(spec=IWishListStorage)
        review = Review(9, "Отзыв", 5, 17, ModerationStatus.NEW)
        wish_list = WishList("Читаю", 17, storage=wish_list_storage)
        user = User("Лея", 17, reviews=[review], wish_lists=[wish_list])
        user.add_support_request("Вопрос")
        self.assertEqual(user.get_reviews(), (review,))
        self.assertEqual(user.get_wish_lists(), (wish_list,))

    def test_new_user_has_no_wish_lists(self):
        self.assertEqual(User("Лея", 17).get_wish_lists(), ())

    def test_get_wish_lists_keeps_initial_lazy_references(self):
        storage = Mock(spec=IWishListStorage)
        previous = WishList("Читаю", 17, storage=storage, books=None)
        user = User("Лея", 17, wish_lists=[previous])
        self.assertIs(user.get_wish_lists()[0], previous)
        storage.get_wish_list.assert_not_called()

    def test_initial_wish_lists_are_copied(self):
        storage = Mock(spec=IWishListStorage)
        previous = WishList("Читаю", 17, storage=storage)
        initial = [previous]
        user = User("Лея", 17, wish_lists=initial)
        initial.clear()
        self.assertEqual(user.get_wish_lists(), (previous,))

    def test_create_wish_list_adds_supplied_object(self):
        storage = Mock(spec=IWishListStorage)
        wish_list = WishList("Читаю", 17, storage=storage)
        user = User("Лея", 17)
        self.assertTrue(user.create_wish_list(wish_list))
        self.assertEqual(user.get_wish_lists(), (wish_list,))

    def test_create_wish_list_rejects_duplicate_name(self):
        storage = Mock(spec=IWishListStorage)
        previous = WishList("Читаю", 17, storage=storage)
        duplicate = WishList("Читаю", 17, storage=storage)
        user = User("Лея", 17, wish_lists=[previous])
        self.assertFalse(user.create_wish_list(duplicate))
        self.assertEqual(user.get_wish_lists(), (previous,))

    def test_create_wish_list_rejects_another_owner(self):
        storage = Mock(spec=IWishListStorage)
        wish_list = WishList("Читаю", 18, storage=storage)
        user = User("Лея", 17)
        self.assertFalse(user.create_wish_list(wish_list))
        self.assertEqual(user.get_wish_lists(), ())

    def test_get_wish_lists_returns_snapshot(self):
        storage = Mock(spec=IWishListStorage)
        user = User("Лея", 17)
        snapshot = user.get_wish_lists()
        wish_list = WishList("Читаю", 17, storage=storage)
        user.create_wish_list(wish_list)
        self.assertEqual(snapshot, ())
        self.assertEqual(user.get_wish_lists(), (wish_list,))

    def test_create_wish_list_leaves_persistence_to_application(self):
        wish_list_storage = Mock(spec=IWishListStorage)
        user_storage = Mock(spec=IUserStorage)
        wish_list = WishList("Читаю", 17, storage=wish_list_storage)
        User("Лея", 17, storage=user_storage).create_wish_list(wish_list)
        wish_list_storage.save.assert_not_called()
        user_storage.save.assert_not_called()

    def test_constructor_rejects_wish_list_from_another_owner(self):
        storage = Mock(spec=IWishListStorage)
        foreign = WishList("Читаю", 18, storage=storage)
        with self.assertRaises(ValueError):
            User("Лея", 17, wish_lists=[foreign])

    def test_constructor_rejects_duplicate_wish_list_names(self):
        storage = Mock(spec=IWishListStorage)
        first = WishList("Читаю", 17, storage=storage)
        duplicate = WishList("Читаю", 17, storage=storage)
        with self.assertRaises(ValueError):
            User("Лея", 17, wish_lists=[first, duplicate])
