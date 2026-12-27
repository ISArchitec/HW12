import unittest
from decimal import Decimal
from unittest.mock import Mock

from account import IUserStorage, User
from application.add_to_cart_scenario import AddToCartScenario
from book import BookDescription, IBookStorage
from order import Cart, ICartStorage, IOfferStorage, Offer, OrderItem


class AddToCartScenarioTest(unittest.TestCase):
    def setUp(self):
        self.users = Mock(spec=IUserStorage)
        self.books = Mock(spec=IBookStorage)
        self.offers = Mock(spec=IOfferStorage)
        self.carts = Mock(spec=ICartStorage)
        self.book = BookDescription(7, 42, actual_offer_id=17)
        self.offer = Offer(17, self.book, Decimal("12.50"), True, 5)
        self.users.get_user_by_id.return_value = User("Лея", 42)
        self.books.get_book_description.return_value = self.book
        self.offers.get_offer.return_value = self.offer

    def scenario(self, *parameters: str) -> AddToCartScenario:
        return AddToCartScenario(self.users, self.books, self.offers, self.carts, list(parameters))

    def test_requires_exactly_three_parameters(self):
        for parameters in ((), ("42",), ("42", "7"), ("42", "7", "1", "extra")):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.scenario(*parameters)

    def test_rejects_malformed_and_out_of_range_values_in_every_position(self):
        for index in range(3):
            for value in ("", "-1", "0", "abc", "1.5", "²", str(2**63), "9" * 4301):
                parameters = ["42", "7", "1"]
                parameters[index] = value
                with self.subTest(index=index, value=value[:20]), self.assertRaises(ValueError):
                    self.scenario(*parameters)

    def test_missing_user_denies_access_before_book_lookup(self):
        self.users.get_user_by_id.return_value = None
        with self.assertRaises(PermissionError):
            self.scenario("42", "7", "1").run()
        self.books.get_book_description.assert_not_called()

    def test_missing_book_propagates_error_without_saving(self):
        self.books.get_book_description.side_effect = KeyError(7)
        with self.assertRaises(KeyError):
            self.scenario("42", "7", "1").run()
        self.carts.save.assert_not_called()

    def test_book_without_actual_offer_does_not_save_cart(self):
        self.books.get_book_description.return_value = BookDescription(7, 42)
        with self.assertRaises(ValueError):
            self.scenario("42", "7", "1").run()
        self.carts.save.assert_not_called()

    def test_missing_referenced_offer_does_not_save_cart(self):
        self.offers.get_offer.side_effect = KeyError(17)
        with self.assertRaises(ValueError):
            self.scenario("42", "7", "1").run()
        self.carts.save.assert_not_called()

    def test_inactive_or_unrelated_offer_does_not_save_cart(self):
        for book, active in ((self.book, False), (self.book, None), (BookDescription(8, 42), True), (None, True)):
            with self.subTest(book=book, active=active):
                self.offers.get_offer.return_value = Offer(17, book, Decimal("12.50"), active, 5)
                with self.assertRaises(ValueError):
                    self.scenario("42", "7", "1").run()
                self.carts.save.assert_not_called()

    def test_new_cart_saves_requested_offer_and_quantity(self):
        self.scenario("42", "7", "2").run()
        self.carts.save.assert_called_once()
        saved = self.carts.save.call_args.args[0]
        self.assertEqual((saved.user_id, [(item.offer.id, item.quantity) for item in saved.get_items()]),
                         (42, [(17, 2)]))

    def test_new_cart_does_not_save_user(self):
        self.scenario("42", "7", "1").run()
        self.users.save.assert_not_called()

    def test_existing_cart_appends_offer_after_existing_item(self):
        previous = Offer(18, BookDescription(8, 42), Decimal("9.00"), True, 5)
        cart = Cart(42, storage=self.carts, items=(OrderItem(previous, 1),))
        self.users.get_user_by_id.return_value = User("Лея", 42, cart=cart)
        self.scenario("42", "7", "2").run()
        self.carts.save.assert_called_once_with(cart)
        self.assertEqual([(item.offer.id, item.quantity) for item in cart.get_items()], [(18, 1), (17, 2)])

    def test_repeated_offer_increments_quantity_in_one_item(self):
        cart = Cart(42, storage=self.carts, items=(OrderItem(self.offer, 2),))
        self.users.get_user_by_id.return_value = User("Лея", 42, cart=cart)
        self.scenario("42", "7", "3").run()
        self.assertEqual([(item.offer.id, item.quantity) for item in cart.get_items()], [(17, 5)])
        self.carts.save.assert_called_once_with(cart)

    def test_lazy_existing_cart_loads_once_before_adding_offer(self):
        previous = Offer(18, BookDescription(8, 42), Decimal("9.00"), True, 5)
        cart = Cart(42, storage=self.carts, items=None)
        self.carts.get_cart.return_value = Cart(42, storage=self.carts, items=(OrderItem(previous, 1),))
        self.users.get_user_by_id.return_value = User("Лея", 42, cart=cart)
        self.scenario("42", "7", "2").run()
        self.carts.get_cart.assert_called_once_with(42)
        self.assertEqual([(item.offer.id, item.quantity) for item in cart.get_items()], [(18, 1), (17, 2)])

    def test_new_offer_cannot_exceed_available_stock(self):
        with self.assertRaises(ValueError):
            self.scenario("42", "7", "6").run()
        self.carts.save.assert_not_called()

    def test_existing_offer_cannot_exceed_available_stock(self):
        cart = Cart(42, storage=self.carts, items=(OrderItem(self.offer, 4),))
        self.users.get_user_by_id.return_value = User("Лея", 42, cart=cart)
        with self.assertRaises(ValueError):
            self.scenario("42", "7", "2").run()
        self.carts.save.assert_not_called()

    def test_zero_stock_cannot_be_added(self):
        self.offers.get_offer.return_value = Offer(17, self.book, Decimal("12.50"), True, 0)
        with self.assertRaises(ValueError):
            self.scenario("42", "7", "1").run()
        self.carts.save.assert_not_called()

    def test_invalid_offer_price_is_rejected_before_save(self):
        for price in (None, Decimal("NaN"), Decimal("-1")):
            with self.subTest(price=price):
                offer = Mock(spec=Offer, id=17, book_description=self.book, price=price, is_actual=True)
                offer.get_amount.return_value = 5
                self.offers.get_offer.return_value = offer
                with self.assertRaises(ValueError):
                    self.scenario("42", "7", "1").run()
                self.carts.save.assert_not_called()

    def test_cart_save_failure_is_propagated(self):
        self.carts.save.side_effect = OSError("offline")
        with self.assertRaises(OSError):
            self.scenario("42", "7", "1").run()
        self.carts.save.assert_called_once()
