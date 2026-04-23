import boto3
import json
import time

# Clients initialize karo
textract = boto3.client('textract')
bedrock = boto3.client('bedrock-runtime')
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('documentdata')

def lambda_handler(event, context):
    # S3 se file details lo
    bucket = event['Records'][0]['s3']['bucket']['name']
    key = event['Records'][0]['s3']['object']['key']
    
    # 1. Extraction: Textract se file padhwao
    textract_response = textract.analyze_document(
        Document={'S3Object': {'Bucket': bucket, 'Name': key}},
        FeatureTypes=['TABLES', 'FORMS']
    )
    
    # Raw text nikalna
    extracted_text = ""
    for block in textract_response['Blocks']:
        if block['BlockType'] == 'LINE':
            extracted_text += block['Text'] + " "

    # 2. Enrichment: Bedrock (Claude) se data structure karo
    prompt = f"Convert this text into clean JSON format with Date, Amount, Vendor: {extracted_text}"
    body = json.dumps({
        "prompt": f"\n\nHuman: {prompt}\n\nAssistant:",
        "max_tokens_to_sample": 1000,
        "temperature": 0.1
    })
    
    # Bedrock call (Model ID check kar lena apne region ke hisaab se)
    bedrock_response = bedrock.invoke_model(body=body, modelId="anthropic.claude-3-sonnet-20240229-v1:0")
    response_body = json.loads(bedrock_response.get('body').read())
    structured_data = response_body.get('completion')

    # 3. Decision Logic (Router)
    # Yahan confidence score logic (90% se kam toh Manual Review)
    confidence_score = 95 
    status = "PENDING_REVIEW" if confidence_score < 90 else "PROCESSED"
    
    # 4. Storage: DynamoDB mein save karo
    table.put_item(
        Item={
            'document_id': key,
            'timestamp': str(time.time()),
            'status': status,
            'extracted_data': structured_data
        }
    )
    
    return {"status": "success", "routing": status}
