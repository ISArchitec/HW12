import unittest
from unittest.mock import Mock, call, patch

from account import User
from account.sqlite_user_storage import SQLiteUserStorage
from book import IReviewStorage, ModerationStatus, Review
from book.i_wish_list_storage import IWishListStorage
from book.wish_list import WishList
from database import UserCredentials, UserRecord
from order import Cart, ICartStorage
from support.i_support_request_storage import ISupportRequestStorage
from support.support_request import SupportRequest


class SQLiteUserStorageTest(unittest.TestCase):
    def setUp(self):
        self.reviews = Mock(spec=IReviewStorage)
        self.wish_lists = Mock(spec=IWishListStorage)
        self.wish_lists.find.return_value = []
        self.support_requests = Mock(spec=ISupportRequestStorage)
        self.cart_storage = Mock(spec=ICartStorage)
        cart_exists = patch("database.carts.exists", return_value=False)
        self.cart_exists = cart_exists.start()
        self.addCleanup(cart_exists.stop)
        history = patch("database.reviews.for_user", return_value=[])
        self.history = history.start()
        self.addCleanup(history.stop)
        support_history = patch("database.support_requests.for_user", return_value=[])
        self.support_history = support_history.start()
        self.addCleanup(support_history.stop)
        atomic = patch("database.atomic")
        atomic.start()
        self.addCleanup(atomic.stop)
        with patch("database.initialize"), patch("database.reviews.initialize"):
            self.storage = SQLiteUserStorage(
                self.reviews, self.wish_lists, self.support_requests, self.cart_storage,
            )

    @patch("database.insert_user")
    def test_create_maps_credentials_and_returns_domain_user(self, insert):
        insert.return_value = UserRecord(id=42, name="Лея")
        user = self.storage.create_user("Лея", "encoded")
        insert.assert_called_once_with(UserCredentials(name="Лея", password_hash="encoded"))
        self.assertEqual((user.id, user.name, user.password_hash), (42, "Лея", "encoded"))

    @patch("database.insert_user", return_value=None)
    def test_create_returns_none_for_duplicate_name(self, insert):
        self.assertIsNone(self.storage.create_user("Лея", "encoded"))

    @patch("database.find_user")
    def test_lookup_maps_credentials_and_returns_domain_user(self, find):
        find.return_value = UserRecord(id=42, name="Лея")
        user = self.storage.get_user("Лея", "encoded")
        find.assert_called_once_with(UserCredentials(name="Лея", password_hash="encoded"))
        self.assertEqual((user.id, user.name, user.password_hash), (42, "Лея", "encoded"))

    @patch("database.find_user", return_value=None)
    def test_lookup_returns_none_for_unknown_credentials(self, find):
        self.assertIsNone(self.storage.get_user("Лея", "wrong"))

    @patch("database.save_user")
    def test_save_uses_id_and_current_credentials(self, save):
        user = User(id=42, name="Лея")
        user.name = "Рей"
        user.password_hash = "new"
        self.assertIsNone(self.storage.save(user))
        save.assert_called_once_with(42, UserCredentials("Рей", "new"))

    @patch("database.save_user", side_effect=FileExistsError)
    def test_save_reports_duplicate_name(self, save):
        with self.assertRaises(FileExistsError):
            self.storage.save(User(id=42, name="Лея", password_hash="encoded"))

    @patch("database.save_user")
    def test_save_rejects_missing_password_hash(self, save):
        user = User(id=42, name="Лея")
        with self.assertRaises(PermissionError):
            self.storage.save(user)
        save.assert_not_called()

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_get_user_by_id_returns_name_and_stored_password_hash(self, read):
        user = self.storage.get_user_by_id(42)
        read.assert_called_once_with(42)
        self.assertEqual((user.id, user.name, user.password_hash), (42, "Лея", "encoded"))

    @patch("database.read_account_by_id", return_value=None)
    def test_get_user_by_id_returns_none_for_unknown_id(self, read):
        self.assertIsNone(self.storage.get_user_by_id(42))

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_user_without_saved_cart_has_no_cart(self, read):
        user = self.storage.get_user_by_id(42)
        self.assertIsNone(user.cart)
        self.cart_exists.assert_called_once_with(42)

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_saved_cart_is_attached_without_loading_items(self, read):
        self.cart_exists.return_value = True
        user = self.storage.get_user_by_id(42)
        self.assertEqual(user.cart.user_id, 42)
        self.cart_storage.get_cart.assert_not_called()

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_accessing_saved_cart_items_loads_once_through_injected_storage(self, read):
        self.cart_exists.return_value = True
        self.cart_storage.get_cart.return_value = Cart(42, storage=self.cart_storage)
        cart = self.storage.get_user_by_id(42).cart
        self.assertEqual((tuple(cart.get_items()), tuple(cart.get_items())), ((), ()))
        self.cart_storage.get_cart.assert_called_once_with(42)

    @patch("database.read_account_by_id", return_value=None)
    def test_missing_account_does_not_check_for_cart(self, read):
        self.assertIsNone(self.storage.get_user_by_id(42))
        self.cart_exists.assert_not_called()

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_user_lookup_queries_only_requested_user_support_ids(self, read):
        self.support_history.return_value = [11, 12]
        user = self.storage.get_user_by_id(42)
        self.assertEqual([request.id for request in user.get_support_requests()], [11, 12])
        self.support_history.assert_called_once_with(42)

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_user_lookup_keeps_support_references_lazy(self, read):
        self.support_history.return_value = [11]
        user = self.storage.get_user_by_id(42)
        self.assertEqual([request.id for request in user.get_support_requests()], [11])
        self.support_requests.get_support_request.assert_not_called()

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_support_reference_loads_selected_request_only_once(self, read):
        self.support_history.return_value = [11, 12]
        self.support_requests.get_support_request.return_value = SupportRequest(12, "Вопрос", 42, "Ответ")
        request = self.storage.get_user_by_id(42).get_support_requests()[1]
        self.assertEqual((request.text, request.get_answer(), request.text), ("Вопрос", "Ответ", "Вопрос"))
        self.support_requests.get_support_request.assert_called_once_with(12)

    @patch("database.read_account_by_id", return_value=None)
    def test_missing_account_does_not_query_support_history(self, read):
        self.assertIsNone(self.storage.get_user_by_id(42))
        self.support_history.assert_not_called()

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_user_lookup_fetches_only_review_ids(self, read):
        self.history.return_value = [11, 12]
        user = self.storage.get_user_by_id(42)
        self.assertEqual([review.id for review in user.get_reviews()], [11, 12])
        self.reviews.get_review.assert_not_called()

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_reading_one_review_loads_its_full_contents_only_once(self, read):
        self.history.return_value = [11, 12]
        self.reviews.get_review.return_value = Review(12, "Текст", 4, 42, ModerationStatus.NEW)
        review = self.storage.get_user_by_id(42).get_reviews()[1]
        self.assertEqual((review.text, review.rating, review.user_id, review.get_moderation_status()),
                         ("Текст", 4, 42, ModerationStatus.NEW))
        self.reviews.get_review.assert_called_once_with(12)

    @patch("database.read_account_by_id", return_value=("Лея", "encoded"))
    def test_user_lookup_keeps_lazy_wish_list_references(self, read):
        reference = WishList("Позже", 42, storage=self.wish_lists, books=None)
        self.wish_lists.find.return_value = [reference]
        user = self.storage.get_user_by_id(42)
        self.assertEqual(user.get_wish_lists(), (reference,))
        self.wish_lists.get_wish_list.assert_not_called()

    @patch("database.save_user")
    def test_save_user_saves_each_wish_list(self, save):
        first = WishList("Позже", 42, storage=self.wish_lists)
        second = WishList("Читаю", 42, storage=self.wish_lists)
        user = User("Лея", 42, "encoded", wish_lists=(first, second))
        self.storage.save(user)
        self.wish_lists.save.assert_has_calls([call(first), call(second)])
        self.assertEqual(self.wish_lists.save.call_count, 2)
