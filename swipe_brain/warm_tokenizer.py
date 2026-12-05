"""Fetch the verified tokenizer asset during build, never during a live request."""
import tiktoken

if __name__ == '__main__':
    tiktoken.get_encoding('cl100k_base')
    print('Tokenizer disponível.')
