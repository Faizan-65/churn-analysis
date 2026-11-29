from feast import Entity
from feast.value_type import ValueType

customer = Entity(name="customer", join_keys=["customerID"], value_type=ValueType.STRING)
