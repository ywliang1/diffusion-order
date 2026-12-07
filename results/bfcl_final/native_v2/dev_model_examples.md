# Actual native BFCL development inputs and model outputs

These are original BFCL questions and saved, EOS-cropped model outputs. Examples were selected after development scoring and illustrate both improvements and regressions; they are not an unbiased sample. No outputs are repaired. The exact complete model prompts are in `dev.jsonl`; their frozen function documentation is reproduced below.

## llada: NPF win against CF — `live_multiple_1048-275-0`

Original conversation:

```json
[
  [
    {
      "role": "user",
      "content": "I need to find accommodation in Paris for myself and one other adult."
    }
  ]
]
```

<details>
<summary>Original candidate function documentation</summary>

```json
[
  {
    "name": "Hotels_2_BookHouse",
    "description": "Books a selected house for a specified duration and number of adults.",
    "parameters": {
      "type": "dict",
      "required": [
        "where_to",
        "number_of_adults",
        "check_in_date",
        "check_out_date"
      ],
      "properties": {
        "where_to": {
          "type": "string",
          "description": "The location of the house to book, in the format of 'City, State', such as 'San Francisco, CA'."
        },
        "number_of_adults": {
          "type": "integer",
          "description": "The number of adults to include in the reservation."
        },
        "check_in_date": {
          "type": "string",
          "description": "The check-in date for the reservation in the format 'MM/DD/YYYY'."
        },
        "check_out_date": {
          "type": "string",
          "description": "The check-out date for the reservation in the format 'MM/DD/YYYY'."
        }
      }
    }
  },
  {
    "name": "Hotels_2_SearchHouse",
    "description": "Search for a house accommodation at a specific location, optionally filtering by laundry service availability, number of adults, and review rating.",
    "parameters": {
      "type": "dict",
      "required": [
        "where_to"
      ],
      "properties": {
        "where_to": {
          "type": "string",
          "description": "The destination where the house is searched for, in the format of 'City, State', such as 'Austin, TX' or 'San Francisco, CA'."
        },
        "has_laundry_service": {
          "type": "string",
          "description": "Indicates if the house should have laundry service available.",
          "enum": [
            "True",
            "False",
            "dontcare"
          ],
          "default": "dontcare"
        },
        "number_of_adults": {
          "type": "integer",
          "description": "The number of adults for the reservation. Use 0 to indicate 'dontcare'.",
          "default": 0
        },
        "rating": {
          "type": "float",
          "description": "The minimum review rating of the house on a scale from 1.0 to 5.0, with 5.0 being the highest. Use 0 to indicate 'dontcare'.",
          "default": 0.0
        }
      }
    }
  }
]
```

</details>

Original BFCL accepted-answer sets (values here encode accepted alternatives, rather than a literal response to emit):

```json
[
  {
    "Hotels_2_SearchHouse": {
      "where_to": [
        "Paris"
      ],
      "number_of_adults": [
        2
      ]
    }
  }
]
```

### CF: parse_error

```python
Sure, do you have any other preferences?
```

### L2R: argument_error

```python
[Hotels_2_SearchHouse(where_to="Paris, France", has_laundry_service="dontcare", number_of_adults=2, rating=4.0)]
```

### NPF: correct

```python
[Hotels_2_SearchHouse(where_to="Paris", number_of_adults=2)]
```

## dream: NPF win against CF — `live_multiple_1012-241-0`

Original conversation:

```json
[
  [
    {
      "role": "user",
      "content": "Could you provide me with a list of synthetic monitoring locations sorted by the creation date, and only showing those that include 'alpha', 'beta', and 'gamma' in their details? Let's have 50 locations starting from first location."
    }
  ]
]
```

<details>
<summary>Original candidate function documentation</summary>

```json
[
  {
    "name": "SyntheticSettingsApi.get_synthetic_location",
    "description": "Retrieves the details of a synthetic monitoring location based on the specified identifier.",
    "parameters": {
      "type": "dict",
      "required": [
        "id"
      ],
      "properties": {
        "id": {
          "type": "string",
          "description": "The unique identifier for the synthetic monitoring location."
        }
      }
    }
  },
  {
    "name": "get_synthetic_locations",
    "description": "Retrieves a list of all available synthetic locations for monitoring. The function supports sorting, pagination, and filtering options to organize and select the desired subset of locations.",
    "parameters": {
      "type": "dict",
      "required": [
        "sort",
        "offset",
        "limit"
      ],
      "properties": {
        "sort": {
          "type": "string",
          "description": "Specifies the field to sort by. Options include 'name' for location name, 'id' for unique identifier, 'created_at' for creation date, or 'updated_at' for the last update date.",
          "enum": [
            "name",
            "id",
            "created_at",
            "updated_at"
          ]
        },
        "offset": {
          "type": "integer",
          "description": "The starting point for the list of locations, used for pagination. Represents the number of records to skip before starting to collect the result set."
        },
        "limit": {
          "type": "integer",
          "description": "The maximum number of locations to return in a single response. Used for pagination."
        },
        "filter": {
          "type": "string",
          "description": "A search filter to apply to the list of locations. Defaults to 'status:active' which retrieves only active locations.",
          "default": "status:active"
        }
      }
    }
  },
  {
    "name": "get_location_summary_list",
    "description": "Retrieves a summary list of synthetic monitoring locations, including the most recent test run data for each location.",
    "parameters": {
      "type": "dict",
      "properties": {
        "include_inactive": {
          "type": "boolean",
          "description": "Determines whether to include inactive locations in the list. By default, only active locations are included.",
          "default": false
        },
        "filter": {
          "type": "string",
          "description": "A query string to filter locations based on specific criteria such as location name or identifier.",
          "default": ""
        },
        "limit": {
          "type": "integer",
          "description": "The maximum number of locations to return. Defaults to 100, which is the maximum.",
          "default": 100
        }
      },
      "required": []
    }
  }
]
```

</details>

Original BFCL accepted-answer sets (values here encode accepted alternatives, rather than a literal response to emit):

```json
[
  {
    "get_synthetic_locations": {
      "sort": [
        "created_at"
      ],
      "offset": [
        0
      ],
      "limit": [
        50
      ],
      "filter": [
        "details:alpha,beta,gamma"
      ]
    }
  }
]
```

### CF: argument_error

```python
[get_synthetic_locations(params={"sort": "created_at", "offset": 0, "limit": 50, "filter": "details:alpha,beta,gamma"})]
```

### L2R: argument_error

```python
[get_synthetic_locations(sort="created_at", offset=0, limit=50, filter="alpha:beta:gamma")]
```

### NPF: correct

```python
[get_synthetic_locations(sort="created_at", offset=0, limit=50, filter="details:alpha,beta,gamma")]
```

## dream: NPF loss against L2R — `live_multiple_64-26-0`

Original conversation:

```json
[
  [
    {
      "role": "user",
      "content": "Can you place an order for five burgers and six chicken wings from id = McDonald's? Each burger has the item ID 'burger123' and each chicken wing has the item ID 'wing456'."
    }
  ]
]
```

<details>
<summary>Original candidate function documentation</summary>

```json
[
  {
    "name": "uber.ride",
    "description": "Finds a suitable Uber ride for customers based on their location, preferred ride type, and maximum wait time.",
    "parameters": {
      "type": "dict",
      "required": [
        "loc",
        "type",
        "time"
      ],
      "properties": {
        "loc": {
          "type": "string",
          "description": "The starting location for the Uber ride, in the format of 'Street Address, City, State'."
        },
        "type": {
          "type": "string",
          "description": "The type of Uber ride the user is ordering.",
          "enum": [
            "plus",
            "comfort",
            "black"
          ]
        },
        "time": {
          "type": "integer",
          "description": "The maximum amount of time, in minutes, the customer is willing to wait for the ride."
        }
      }
    }
  },
  {
    "name": "uber.eat.order",
    "description": "Place an order for food delivery from a specified restaurant on Uber Eats, including the items to order and their quantities.",
    "parameters": {
      "type": "dict",
      "required": [
        "restaurant_id",
        "items"
      ],
      "properties": {
        "restaurant_id": {
          "type": "string",
          "description": "The unique identifier of the chosen restaurant."
        },
        "items": {
          "type": "array",
          "items": {
            "type": "dict",
            "properties": {
              "item_id": {
                "type": "string",
                "description": "The unique identifier of the selected item."
              },
              "quantity": {
                "type": "integer",
                "description": "The number of units of the item to order."
              }
            }
          },
          "description": "An array of items selected for the order, each with details such as item identifier and quantity."
        },
        "delivery_instructions": {
          "type": "string",
          "description": "Special instructions for the delivery person, such as gate codes or drop-off preferences.",
          "default": ""
        }
      }
    }
  },
  {
    "name": "get_current_weather",
    "description": "Retrieves the current weather conditions for a specified location.",
    "parameters": {
      "type": "dict",
      "required": [
        "location"
      ],
      "properties": {
        "location": {
          "type": "string",
          "description": "The geographical location for the weather data, in the format of 'City, State', such as 'San Francisco, CA' or 'New York, NY'."
        },
        "unit": {
          "type": "string",
          "description": "The unit of temperature for the weather data.",
          "enum": [
            "celsius",
            "fahrenheit"
          ],
          "default": "fahrenheit"
        }
      }
    }
  }
]
```

</details>

Original BFCL accepted-answer sets (values here encode accepted alternatives, rather than a literal response to emit):

```json
[
  {
    "uber.eat.order": {
      "restaurant_id": [
        "McDonald's"
      ],
      "items": [
        [
          {
            "item_id": [
              "burger123"
            ],
            "quantity": [
              5
            ]
          },
          {
            "item_id": [
              "wing456"
            ],
            "quantity": [
              6
            ]
          }
        ]
      ],
      "delivery_instructions": [
        ""
      ]
    }
  }
]
```

### CF: parse_error

```python
[uber.eat.order(restaurant_id="McDonald's", items [{"item_id": "burger123", "quantity": 5}, {"item_id": "wing456", "quantity": 6}])]
```

### L2R: correct

```python
[uber.eat.order(restaurant_id="McDonald's", items=[{"item_id": "burger123", "quantity": 5}, {"item_id": "wing456", "quantity": 6}])
```

### NPF: parse_error

```python
[uber.eat.order(restaurant_id="McDonald's", items [{"item_id": "burger123", "quantity": 5}, {"item_id": "wing456", "quantity": 6}])]
```
