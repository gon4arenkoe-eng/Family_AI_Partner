from .contracts import ComputeRoute


def degrade_route(route,*,emergency_active):
    if not emergency_active:return route
    return route if route in {ComputeRoute.ROUTE_4,ComputeRoute.ROUTE_5} else ComputeRoute.ROUTE_1
