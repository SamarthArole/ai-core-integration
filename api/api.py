import json
import os
import logging
from main import app
from starlette import status
from fastapi import Form
from gen_ai_hub.orchestration.service import OrchestrationService
from gen_ai_hub.orchestration.models.config import OrchestrationConfig
from gen_ai_hub.orchestration.models.message import SystemMessage, UserMessage
from gen_ai_hub.orchestration.models.template import Template, TemplateValue
from gen_ai_hub.orchestration.models.llm import LLM
from gen_ai_hub.orchestration.models.data_masking import DataMasking
from gen_ai_hub.orchestration.models.sap_data_privacy_integration import SAPDataPrivacyIntegration, MaskingMethod, ProfileEntity
from sap import cf_logging
cf_logging.init()

logger = logging.getLogger("llmproxy.logger")


sysText = '''
You are an AI assistant that extracts user intent (assign/revoke), email address, and groups from a given administrative command.

For example, if the message is:
"Please assign john@example.com to Developers and Admins"

The response must be in the following JSON format:
{
  "intent": "assign",
  "email": "john@example.com",
  "groups": ["Developers", "Admins"]
}

**Instructions:**
- "intent" must be either "assign" or "revoke" based on the user's command.
- Extract exactly one valid email.
- Extract group names as an array of strings. Preserve capitalization and spacing.
- Respond only with valid JSON in the above format.
'''


userText = '''
Extract the intent, email, and list of groups from the following input:

Input: {{?text}}
'''


template = Template(
    messages=[
        SystemMessage(sysText),
        UserMessage(userText)
    ],
    response_format="json_object"
)

llm = LLM(name="gemini-2.0-flash", version="001", parameters={"max_tokens": 400})

data_masking = DataMasking(
    providers=[
        SAPDataPrivacyIntegration(
            method=MaskingMethod.ANONYMIZATION,  # or MaskingMethod.PSEUDONYMIZATION
            entities=[
                ProfileEntity.EMAIL,
                ProfileEntity.PHONE,
                ProfileEntity.PERSON,
                ProfileEntity.ORG,
                ProfileEntity.LOCATION
            ]
        )
    ]
)

config = OrchestrationConfig(template = template, llm = llm, data_masking=data_masking)
orchestration_service = OrchestrationService(api_url=os.environ['API_URL'], config = config)


@app.post('/extractAttributes', status_code = status.HTTP_200_OK)
def extract_order_details(message: str = Form(...)):
    # Store original input before masking
    original_message = message

    # Run orchestration
    result = orchestration_service.run(template_values=[
        TemplateValue(name = "text", value = message)
    ])

    logger.info(result)

    content = result.orchestration_result.choices[0].message.content
    try:
        response = json.loads(content)

        # Reverse masking: Replace masked email with original from the message
        # You can improve this with regex or NLP for better accuracy
        if 'email' in response:
            import re

            # Extract email from original message
            email_match = re.search(r'[\w\.-]+@[\w\.-]+', original_message)
            if email_match:
                original_email = email_match.group(0)
                response['email'] = original_email

    except Exception as e:
        logger.error(f"Error parsing response or unmasking: {str(e)}")
        response = {
            "error": content
        }

    return response
