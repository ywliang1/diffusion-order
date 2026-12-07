# Original BFCL development examples

These are literal entries from the installed BFCL snapshot, reserved for development.
They are not generated scenarios. The runner adds BFCL's official system instructions
and language hints; exact inference messages are stored in `dev.jsonl` under `messages`.
The entire assistant response starts masked. References below are not model predictions
and are never supplied to the generation routine.

## simple_python_149

Task: argument_filling. Candidate functions: 1.

### Original request/messages

```json
[
  [
    {
      "role": "user",
      "content": "What's the current stock price of Apple and Microsoft?"
    }
  ]
]
```

### Original complete function documentation

```json
[
  {
    "name": "get_stock_price",
    "description": "Retrieves the current stock price of the specified companies",
    "parameters": {
      "type": "dict",
      "properties": {
        "company_names": {
          "type": "array",
          "items": {
            "type": "string"
          },
          "description": "The list of companies for which to retrieve the stock price."
        }
      },
      "required": [
        "company_names"
      ]
    }
  }
]
```

### One reference output (not a prediction)

```python
[get_stock_price(company_names=['Apple', 'Microsoft'])]
```

```json
[{"function": "get_stock_price", "parameters": {"company_names": ["Apple", "Microsoft"]}}]
```

## live_multiple_64-26-0

Task: function_selection_and_argument_filling. Candidate functions: 3.

### Original request/messages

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

### Original complete function documentation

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

### One reference output (not a prediction)

```python
[uber.eat.order(restaurant_id="McDonald's", items=[{'item_id': 'burger123', 'quantity': 5}, {'item_id': 'wing456', 'quantity': 6}])]
```

```json
[{"function": "uber.eat.order", "parameters": {"restaurant_id": "McDonald's", "items": [{"item_id": "burger123", "quantity": 5}, {"item_id": "wing456", "quantity": 6}]}}]
```

## Decoding sequence

- L2R writes the whole response from left to right.
- CF chooses each next output token by confidence over the remaining masks.
- NPF (Python) writes its own prefix through the first recognizable `function_name(`,
  then uses CF for the remaining masks. It is not given the reference name or boundary.
- Every diffusion run fills all 384 slots before the EOS cut. Malformed or wrong calls
  remain in scoring. Qwen is a separately generated autoregressive reference.

For the food-order example, the original answer set contains alternatives inside each
item dictionary. Those are scoring alternatives, not literal list-valued quantities.
The pinned official JSON regex parser mishandles this nested structure; the protocol
prespecifies strict JSON plus the official AST checker and retains the original
pipeline's score alongside it. No native request or ground truth is rewritten.
