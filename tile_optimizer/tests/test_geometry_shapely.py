# tests/test_geometry_shapely.py
import pytest
from shapely.geometry import Point, Polygon

@pytest.fixture
def square():
    """单位正方形 (0,0)–(10,10)"""
    return Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])

@pytest.fixture
def triangle():
    """三角形 (0,0)-(10,0)-(5,10)"""
    return Polygon([(0, 0), (10, 0), (5, 10)])

class TestPointInPolygon:

    # ---------- 正方形 ----------
    @pytest.mark.parametrize("pt", [(5, 5), (1, 1), (9, 9)])
    def test_square_inside(self, square, pt):
        p = Point(pt)
        assert square.contains(p)    # strictly inside
        assert square.covers(p)      # covers == inside ∪ boundary

    @pytest.mark.parametrize("pt", [(-1, 5), (11, 5), (5, -1), (5, 11)])
    def test_square_outside(self, square, pt):
        p = Point(pt)
        assert not square.covers(p)  # 不在内部也不在边界
        assert not square.contains(p)

    @pytest.mark.parametrize("pt", [(0, 5), (5, 0), (10, 5), (5, 10)])
    def test_square_boundary(self, square, pt):
        p = Point(pt)
        # contains() 对边界点返回 False；covers() 返回 True
        assert not square.contains(p)
        assert square.covers(p)
        assert square.touches(p)     # touches() 仅在边界时为 True

    # ---------- 三角形 ----------
    @pytest.mark.parametrize("pt", [(5, 3), (3, 2)])
    def test_triangle_inside(self, triangle, pt):
        assert triangle.contains(Point(pt))

    @pytest.mark.parametrize("pt", [(5, 12), (-1, 0)])
    def test_triangle_outside(self, triangle, pt):
        assert not triangle.covers(Point(pt))

    @pytest.mark.parametrize("pt", [(0, 0), (5, 0), (5, 10)])
    def test_triangle_boundary(self, triangle, pt):
        p = Point(pt)
        assert triangle.touches(p)
        assert triangle.covers(p)
        assert not triangle.contains(p)