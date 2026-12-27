import json
import unittest

from web_service.image_response import ImageResponse


class ImageResponseTest(unittest.TestCase):
    def test_serializes_media_type_and_binary_content_as_base64(self):
        body = ImageResponse("image/png", b"\x00\xff\xfe\x01").to_json()
        self.assertEqual(json.loads(body), {"media_type": "image/png", "content_base64": "AP/+AQ=="})
