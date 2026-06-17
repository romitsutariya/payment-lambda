def process_payment(event):
    try:
        # Enhanced input validation
        if 'card_token' not in event or not isinstance(event['card_token'], str):
            raise ValueError('Invalid card token format')
        
        if 'amount' not in event or not isinstance(event['amount'], (int, float)) or event['amount'] <= 0:
            raise ValueError('Invalid amount')
        
        if 'currency' not in event or event['currency'].upper() not in ['USD', 'EUR', 'GBP']:
            raise ValueError('Unsupported currency')
        
        # Existing processing logic...
        
        return {
            'statusCode': 200,
            'body': 'Payment processed successfully'
        }
    except ValueError as e:
        # Detailed logging
        import logging
        logging.error(f"Payment validation error: {str(e)}")
        return {
            'statusCode': 400,
            'body': f'Invalid request: {str(e)}'
        }
    except Exception as e:
        logging.error(f"Unexpected error: {str(e)}")
        return {
            'statusCode': 500,
            'body': 'Internal server error'
        }