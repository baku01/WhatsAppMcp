from unittest.mock import patch
import whatsapp
from models import Message, MessageContext

@patch('database.list_messages')
@patch('database.get_message_context')
def test_list_messages_with_context(mock_get_context, mock_list_messages):
    # Setup mocks
    msg1 = Message(
        timestamp=None, sender="me", content="hi", is_from_me=True, 
        chat_jid="123", id="1", chat_name="Test"
    )
    
    mock_list_messages.return_value = [msg1]
    
    mock_context = MessageContext(
        message=msg1,
        before=[],
        after=[]
    )
    mock_get_context.return_value = mock_context
    
    # Run
    results = whatsapp.list_messages(include_context=True)
    
    # Verify
    assert len(results) == 1
    assert results[0] == msg1
    mock_get_context.assert_called_with("1", 1, 1)

@patch('database.list_messages')
def test_list_messages_no_context(mock_list_messages):
    msg1 = Message(
        timestamp=None, sender="me", content="hi", is_from_me=True, 
        chat_jid="123", id="1", chat_name="Test"
    )
    mock_list_messages.return_value = [msg1]
    
    results = whatsapp.list_messages(include_context=False)
    
    assert len(results) == 1
    assert results[0] == msg1
