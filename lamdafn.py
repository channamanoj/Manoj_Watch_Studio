
import json
import boto3

from decimal import Decimal
from pathlib import Path
from boto3.dynamodb.conditions import Key


# DynamoDB connection

dynamodb = boto3.resource('dynamodb')

products_table = dynamodb.Table('watch_products')
wishlist_table = dynamodb.Table('watch_wishlist')


# Lambda entry point

def lambda_handler(event, context):

    try:

        method = event.get('httpMethod', '')

        query = event.get('queryStringParameters') or {}

        action = query.get('action', 'home')

        # Display frontend

        if method == 'GET' and action == 'home':

            html = Path(__file__).with_name(
                'index.html'
            ).read_text(encoding='utf-8')

            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'text/html; charset=utf-8'
                },
                'body': html
            }

        # Retrieve watch catalogue

        if method == 'GET' and action == 'products':

            return json_response(
                200, get_products()
            )

        # Wishlist requires authenticated user

        if action == 'wishlist':

            claims = (
                event.get('requestContext', {})
                .get('authorizer', {})
                .get('claims', {})
            )

            user_id = claims.get('sub')

            if not user_id:

                return json_response(401, {
                    'message': 'Please log in'
                })

            if method == 'GET':

                return json_response(
                    200, get_wishlist(user_id)
                )

            if method in ['POST', 'DELETE']:

                data = json.loads(
                    event.get('body') or '{}'
                )

                product_id = data.get('product_id')

                if not isinstance(product_id, str) or not product_id:

                    return json_response(400, {
                        'message': 'Invalid product ID'
                    })

                if method == 'POST':

                    product = products_table.get_item(
                        Key={'product_id': product_id}
                    ).get('Item')

                    if not product:

                        return json_response(404, {
                            'message': 'Product not found'
                        })

                    add_wishlist(user_id, product_id)

                    return json_response(200, {
                        'message': 'Added to wishlist'
                    })

                if method == 'DELETE':

                    remove_wishlist(user_id, product_id)

                    return json_response(200, {
                        'message': 'Removed from wishlist'
                    })

        return json_response(404, {
            'message': 'Route not found'
        })

    except Exception as e:

        print(str(e))

        return json_response(500, {
            'message': 'Internal server error'
        })


# Retrieve products from DynamoDB

def get_products():

    response = products_table.scan()

    items = response.get('Items', [])

    while 'LastEvaluatedKey' in response:

        response = products_table.scan(
            ExclusiveStartKey=response['LastEvaluatedKey']
        )

        items.extend(response.get('Items', []))

    return items


# Add watch to wishlist

def add_wishlist(user_id, product_id):

    wishlist_table.put_item(
        Item={
            'user_id': user_id,
            'product_id': product_id
        }
    )


# Retrieve user's wishlist

def get_wishlist(user_id):

    response = wishlist_table.query(
        KeyConditionExpression=Key('user_id').eq(user_id)
    )

    items = response.get('Items', [])

    while 'LastEvaluatedKey' in response:

        response = wishlist_table.query(
            KeyConditionExpression=Key('user_id').eq(user_id),
            ExclusiveStartKey=response['LastEvaluatedKey']
        )

        items.extend(response.get('Items', []))

    return items


# Remove watch from wishlist

def remove_wishlist(user_id, product_id):

    wishlist_table.delete_item(
        Key={
            'user_id': user_id,
            'product_id': product_id
        }
    )


# Convert DynamoDB Decimal values to JSON

def decimal_converter(value):

    if isinstance(value, Decimal):

        return float(value)

    raise TypeError('Unsupported data type')


# Return JSON response

def json_response(status, data):

    return {
        'statusCode': status,
        'headers': {
            'Content-Type': 'application/json'
        },
        'body': json.dumps(
            data,
            default=decimal_converter
        )
    }
