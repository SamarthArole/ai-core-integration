const axios = require('axios');
const FormData = require('form-data');

exports.handler = async function (context, event, callback) {
  const twiml = new Twilio.twiml.MessagingResponse(); // for WhatsApp messages

  const userMessage = event.Body;
  const userNumber = event.WaId.slice(-10); // Extract last 10 digits (India logic)

  console.log(`[Incoming Message] From: ${userNumber}, Text: ${userMessage}`);

  // Step 1: Get Access Token via Basic Auth
  const tokenConfig = {
    method: 'post',
    url: 'https://da9ece23trial.authentication.ap21.hana.ondemand.com/oauth/token?grant_type=client_credentials',
    headers: {
      'Authorization': 'Basic c2ItYXBpX3Rlc3RpbmctZGE5ZWNlMjN0cmlhbC1kZXYhdDcyNzQ5OjUxNjVhY2ZhLTU0ZWYtNDU3Yi05ZGM4LWIyNDI0ZjM1NjhjNCR0ak0xYXhmeXd3Zm83eDg4cXg0NW5HSkdzbkg1dV9iN20yb3p0SV9BM0JnPQ==', // base64(client_id:client_secret)
      'Content-Type': 'application/x-www-form-urlencoded'
    }
  };

  let accessToken;
  try {
    const tokenResponse = await axios(tokenConfig);
    accessToken = tokenResponse.data.access_token;
    console.log(`[Token] Fetched access token.`);
  } catch (err) {
    console.error('[Token Error]', err);
    twiml.message('❌ Failed to authenticate with the server.');
    return callback(null, twiml);
  }

  // Step 2: Send message to your CAP chatbot handler
  const chatbotPayload = {
    input: userMessage
  };

  try {
    const chatbotResponse = await axios.post(
      'https://da9ece23trial-dev-api-testing-srv.cfapps.ap21.hana.ondemand.com/odata/v4/ChatbotService/handleChatbotInput',
      chatbotPayload,
      {
        headers: {
          'Authorization': `Bearer ${accessToken}`,
          'Content-Type': 'application/json'
        }
      }
    );

    const reply = chatbotResponse.data.message || '✅ Request processed.';
    console.log('[CAP Response]', reply);
    twiml.message(reply);

  } catch (err) {
    console.error('[CAP Error]', err.response?.data || err.message);
    twiml.message('⚠️ Failed to process your request.');
  }

  // Step 3: Return response to Twilio (WhatsApp)
  return callback(null, twiml);
};
