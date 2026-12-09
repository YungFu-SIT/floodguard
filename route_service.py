import math


class RouteService:
    """Reject candidate route segments that intersect a verified demo flood circle."""
    RADIUS = 250
    # Broad map extent, not a coastline or national boundary.
    SINGAPORE_MAP_BOUNDS = (1.16, 1.49, 103.59, 104.10)

    @classmethod
    def within_map_extent(cls, point):
        south, north, west, east = cls.SINGAPORE_MAP_BOUNDS
        return (isinstance(point, (list, tuple)) and len(point) == 2
                and all(isinstance(coordinate, (float, int)) and not isinstance(coordinate, bool)
                        and math.isfinite(coordinate) for coordinate in point)
                and south <= point[0] <= north and west <= point[1] <= east)

    @staticmethod
    def distance_to_segment(center, start, end):
        center_latitude, center_longitude = center
        def project(point):
            return ((point[1]-center_longitude)*111320*math.cos(math.radians(center_latitude)), (point[0]-center_latitude)*111320)
        start_x, start_y = project(start)
        end_x, end_y = project(end)
        segment_dx, segment_dy = end_x-start_x, end_y-start_y
        projection_fraction = max(0, min(1, -(start_x*segment_dx+start_y*segment_dy)/(segment_dx*segment_dx+segment_dy*segment_dy))) if segment_dx or segment_dy else 0
        return math.hypot(start_x+projection_fraction*segment_dx, start_y+projection_fraction*segment_dy)

    def screen(self, path, zones):
        if not isinstance(path, (list, tuple)) or len(path) < 2 or not all(self.within_map_extent(point) for point in path):
            return False
        return not any(self.distance_to_segment(zone, segment_start, segment_end) <= self.RADIUS for zone in zones for segment_start,segment_end in zip(path,path[1:]))
