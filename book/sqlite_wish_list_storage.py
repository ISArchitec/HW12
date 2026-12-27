from book.book_description import BookDescription
from book.i_book_storage import IBookStorage
from book.i_wish_list_storage import IWishListStorage
from book.wish_list import WishList
from database import wish_lists
from database.wish_list_record import WishListRecord


class SQLiteWishListStorage(IWishListStorage):
    def __init__(self, book_storage: IBookStorage):
        self._books = book_storage
        wish_lists.initialize()

    def get_wish_list(self, user_id: int, name: str) -> WishList:
        record = wish_lists.get_wish_list(user_id, name)
        books = (BookDescription(book_id, storage=self._books) for book_id in record.book_description_ids)
        return WishList(record.name, record.user_id, storage=self, books=books)

    def find(self, user_id: int, name: str) -> list[WishList]:
        return [WishList(record.name, record.user_id, storage=self, books=None)
                for record in wish_lists.find(user_id, name)]

    def save(self, wish_list: WishList) -> None:
        record = WishListRecord(wish_list.user_id, wish_list.name, tuple(book.id for book in wish_list.get_books()))
        wish_lists.save(record)

    def delete(self, wish_list: WishList) -> None:
        wish_lists.delete(wish_list.user_id, wish_list.name)
