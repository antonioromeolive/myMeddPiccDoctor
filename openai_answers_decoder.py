# ---------------------------------------------------------------------------
# MIT License - Copyright (c) 2026 Antonio Romeo
# Author:  Antonio Romeo
# Version: 1.0
# Date:    2026-03-14
# ---------------------------------------------------------------------------
import rom_const as rc

def get_answer(data) -> str:
    """ This is just the same as get_content so far """
    return get_content(data)

def get_answer_from_completion(data) -> str:
    """ This is used for models that do not support chat completions, like GPT-3.5 """
    result = ""
    if 'choices' in data and len(data['choices']) > 0:
        result = data['choices'][0].get('text', '')
    return result  # Return empty string if no choices are available

def describe_incompleteness(response) -> str | None:
    """
    If the Responses API response is incomplete, return a human-readable
    description of the reason. If it's complete, return None.

    Works with both dicts and SDK objects.
    """
    def _get(obj, name, default=None):
        if obj is None:
            return default
        if isinstance(obj, dict):
            return obj.get(name, default)
        return getattr(obj, name, default)

    status = _get(response, "status")
    if status != "incomplete":
        return None

    incomplete_details = _get(response, "incomplete_details", {}) or {}
    reason = _get(incomplete_details, "reason")

    # Map known reasons to friendly messages
    reason_map = {
        "max_output_tokens": (
            "Response is incomplete: reached the max_output_tokens limit "
            "(all available output tokens were consumed)."
        ),
        "content_filter": (
            "Response is incomplete: blocked or truncated by content filters."
        ),
        "error": (
            "Response is incomplete due to an internal error during generation."
        ),
        "aborted": (
            "Response is incomplete: generation was aborted before finishing."
        ),
        # you can add more mappings here as OpenAI introduces new reasons
    }

    if not reason:
        return "Response is incomplete, but no reason was provided."

    return reason_map.get(
        reason,
        f"Response is incomplete: reason='{reason}'."
    )

def is_response_complete(response) -> bool:
    """
    Return True if the Responses API response is complete,
    False if it is incomplete.

    Works with both dicts and SDK response objects.
    """
    return not is_response_incomplete(response)

def is_response_incomplete(response) -> bool:
    """
    Return True if the Responses API response is incomplete,
    False if it is complete.

    Works with both dicts and SDK response objects.
    """
    def _get(obj, name, default=None):
        if obj is None:
            return default
        if isinstance(obj, dict):
            return obj.get(name, default)
        return getattr(obj, name, default)

    status = _get(response, "status")
    return status == "incomplete"

def get_answer_from_response(data) -> str:
    """ This is used for models that do not support chat completions, like GPT-3.5 """
    result: str = rc.AITALKER_NOANSWER_STRING

    if not is_response_incomplete(data):
      output = data.get('output', [])
      if len(output) > 1:
          content = output[1].get('content', [])
          if len(content) > 0:
              result = content[0].get('text', rc.AITALKER_NOANSWER_STRING)
      else:
        result = rc.AITALKER_NOANSWER_STRING

    return result  # Return empty string if no choices are available

def get_incomplete_reason(response) -> str | None:
    """
    Returns the 'incomplete reason' from a Responses API response,
    or None if the response is complete.

    Works with both dicts and SDK objects.
    """
    # Helper to read attributes/keys transparently
    def _get(obj, name, default=None):
        if obj is None:
            return default
        if isinstance(obj, dict):
            return obj.get(name, default)
        return getattr(obj, name, default)

    status = _get(response, "status")

    # If it's not explicitly marked as incomplete, treat as complete
    if status != "incomplete":
        return None

def get_content(data)->str:
    """ return the actual answer from a Azure OpenAI query """
    return data['choices'][0]['message'].get('content') if data.get('choices') and data['choices'][0].get('message') else None

def get_reasoning_summary(data)->str:
    reasoning_summaries = []

    for item in data.output:
        if item.type == "reasoning":
            # item.summary is a list of summary parts; each has .text
            for part in item.summary:
                # often part.type == "summary_text"
                reasoning_summaries.append(part.text)

    reasoning_summary:str = "".join(reasoning_summaries) if reasoning_summaries else None
    return reasoning_summary

def get_role(data):
    return data['choices'][0]['message'].get('role') if data.get('choices') and data['choices'][0].get('message') else None

def get_model(data):
    return data.get('model')

def get_total_tokens(data) ->int:
    """Returns the total number of tokens used in the response (supports both OpenAI and reasoning formats)."""
    result:int = 0
    # OpenAI format
    if "usage" in data and "total_tokens" in data["usage"]:
        result = data["usage"]["total_tokens"]
    # Reasoning format
    if "usage" in data and "output_tokens" in data["usage"]:
        result = data["usage"]["output_tokens"] + data["usage"].get("input_tokens", 0)

    return result

def get_completion_tokens(data) ->int:
    """Returns the number of completion tokens used in the response (supports both OpenAI and reasoning formats)."""
    result:int = 0
    # OpenAI format
    if "usage" in data and "completion_tokens" in data["usage"]:
        result = data["usage"]["completion_tokens"]
    # Reasoning format
    if "usage" in data and "output_tokens" in data["usage"]:
        result = data["usage"]["output_tokens"]
    return result

def get_prompt_tokens(data)->int:
    """Returns the number of prompt tokens used in the response (supports both OpenAI and reasoning formats)."""
    result:int = 0
    # OpenAI format
    if "usage" in data and "prompt_tokens" in data["usage"]:
        result = data["usage"]["prompt_tokens"]
    # Reasoning format
    if "usage" in data and "input_tokens" in data["usage"]:
        result = data["usage"]["input_tokens"]
    return result

def get_reasoning_tokens(data)->int:
    """Returns the number of reasoning tokens if present (supports both OpenAI and reasoning formats)."""
    result:int = 0
    # OpenAI format (not present)
    # Reasoning format
    if "usage" in data:
        # Newer OpenAI/Anthropic-like format
        details = data["usage"].get("completion_tokens_details") or {}
        if "reasoning_tokens" in details:
            result = details["reasoning_tokens"]
        # Some APIs may use output_tokens_details
        details = data["usage"].get("output_tokens_details") or {}
        if "reasoning_tokens" in details:
            result = details["reasoning_tokens"]
    return result

if __name__ == '__main__':
    print("OpenAI Answers Decoder - not an executable module.")

#below a typical response from OpenAI API. try to encapsulate... not sure if this answer contains all fields....
"""
{
  "id": "chatcmpl-8jOoVLNTzbAOW4AxYEkTUSNwn4I2u",
  "choices": [
    {
      "finish_reason": "stop",
      "index": 0,
      "logprobs": null,
      "message": {
        "content": "TEST OK 74\n\nConversation Length: 1 message\nToken Count: 1 token\nNumber of Words: 1 word",
        "role": "assistant",
        "function_call": null,
        "tool_calls": null
      }
    }
  ],
  "created": 1705830835,
  "model": "gpt-4",
  "object": "chat.completion",
  "system_fingerprint": "fp_6d044fb900",
  "usage": {
    "completion_tokens": 26,
    "prompt_tokens": 188,
    "total_tokens": 214
  }
}


payload = {
    "messages": [
        {
            "role": "system",
            "content": [
                {
                    "type": "text",
                    "text": "You are an AI assistant that helps people find information."
                }
            ]
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{encoded_image}"
                    }
                },
                {
                    "type": "text",
                    "text": "describe the image"
                }
            ]
        },
    ],
    "temperature": 0.7,
    "top_p": 0.95,
    "max_tokens": 800
}

SAMPLE 1 NO REASONING
{
  "id": "chatcmpl-AEj7pKFoiTqDPHuxOcirA9KIvf3yz",
  "choices": [
    {
      "finish_reason": "stop",
      "index": 0,
      "logprobs": null,
      "message": {
        "content": "Writing your first Python API is an exciting step in developing software that can communicate with other applications. An API (Application Programming Interface) allows different software systems to interact with each other, enabling data exchange and functionality sharing. Here are the steps you should consider when creating your first Python API...truncated for brevity.",
        "refusal": null,
        "role": "assistant",
        "function_call": null,
        "tool_calls": null
      },
      "content_filter_results": {
        "hate": {
          "filtered": false,
          "severity": "safe"
        },
        "protected_material_code": {
          "filtered": false,
          "detected": false
        },
        "protected_material_text": {
          "filtered": false,
          "detected": false
        },
        "self_harm": {
          "filtered": false,
          "severity": "safe"
        },
        "sexual": {
          "filtered": false,
          "severity": "safe"
        },
        "violence": {
          "filtered": false,
          "severity": "safe"
        }
      }
    }
  ],
  "created": 1728073417,
  "model": "o1-2024-12-17",
  "object": "chat.completion",
  "service_tier": null,
  "system_fingerprint": "fp_503a95a7d8",
  "usage": {
    "completion_tokens": 1843,
    "prompt_tokens": 20,
    "total_tokens": 1863,
    "completion_tokens_details": {
      "audio_tokens": null,
      "reasoning_tokens": 448
    },
    "prompt_tokens_details": {
      "audio_tokens": null,
      "cached_tokens": 0
    }
  },
  "prompt_filter_results": [
    {
      "prompt_index": 0,
      "content_filter_results": {
        "custom_blocklists": {
          "filtered": false
        },
        "hate": {
          "filtered": false,
          "severity": "safe"
        },
        "jailbreak": {
          "filtered": false,
          "detected": false
        },
        "self_harm": {
          "filtered": false,
          "severity": "safe"
        },
        "sexual": {
          "filtered": false,
          "severity": "safe"
        },
        "violence": {
          "filtered": false,
          "severity": "safe"
        }
      }
    }
  ]
}

SAMPLE 2 with REASONING:
{
  "id": "resp_68007e26b2cc8190b83361014f3a78c50ae9b88522c3ad24",
  "created_at": 1744862758.0,
  "error": null,
  "incomplete_details": null,
  "instructions": null,
  "metadata": {},
  "model": "o4-mini",
  "object": "response",
  "output": [
    {
      "id": "rs_68007e2773bc8190b5b8089949bfe13a0ae9b88522c3ad24",
      "summary": [
        {
          "text": "**Summarizing neural text degeneration**\n\nThe user's asking about \"The Curious Case of Neural Text Degeneration,\" a paper by Ari Holtzman et al. from 2020. It explains how certain decoding strategies produce repetitive and dull text. In contrast, methods like nucleus sampling yield more coherent and diverse outputs. The authors introduce metrics like surprisal and distinct-n for evaluation and suggest that maximum likelihood decoding often favors generic continuations, leading to loops and repetitive patterns in longer texts. They promote sampling from truncated distributions for improved text quality.",
          "type": "summary_text"
        },
        {
          "text": "**Explaining nucleus sampling**\n\nThe authors propose nucleus sampling, which captures a specified mass of the predictive distribution, improving metrics such as coherence and diversity. They identify a \"sudden drop\" phenomenon in token probabilities, where a few tokens dominate, leading to a long tail. By truncating this at a cumulative probability threshold, they aim to enhance text quality compared to top-k sampling. Their evaluations include human assessments, showing better results in terms of BLEU scores and distinct-n measures. Overall, they highlight how decoding strategies influence quality and recommend adaptive techniques for improved outcomes.",
          "type": "summary_text"
        }
      ],
      "type": "reasoning",
      "status": null
    },
    {
      "id": "msg_68007e35c44881908cb4651b8e9972300ae9b88522c3ad24",
      "content": [
        {
          "annotations": [],
          "text": "Researchers first became aware that neural language models, when used to generate long stretches of text with standard "maximum‐likelihood" decoding (greedy search, beam search, etc.), often produce bland, repetitive or looping output. The 2020 paper "The Curious Case of Neural Text Degeneration" (Holtzman et al.) analyzes this failure mode and proposes a simple fix—nucleus (top‑p) sampling—that dramatically improves output quality.\n\n1. The Problem: Degeneration  \n   • With greedy or beam search, models tend to pick very high‑probability tokens over and over, leading to loops ("the the the…") or generic, dull continuations.  \n   • Even sampling with a fixed top‑k (e.g. always sample from the 40 most likely tokens) can be suboptimal: if the model's probability mass is skewed, k may be too small (overly repetitive) or too large (introducing incoherence).\n\n2. Why It Happens: Distributional Peakedness  \n   • At each time step the model's predicted next‐token distribution often has one or two very high‑probability tokens, then a long tail of low‑probability tokens.  \n   • Maximum‐likelihood decoding zeroes in on the peak, collapsing diversity.  \n   • Uniform sampling over a large k allows low‑probability "wild" tokens, harming coherence.\n\n3. The Fix: Nucleus (Top‑p) Sampling  \n   • Rather than fixing k, dynamically truncate the distribution to the smallest set of tokens whose cumulative probability ≥ p (e.g. p=0.9).  \n   • Then renormalize and sample from that "nucleus."  \n   • This keeps only the "plausible" mass and discards the improbable tail, adapting to each context.\n\n4. Empirical Findings  \n   • Automatic metrics (distinct‑n, repetition rates) and human evaluations show nucleus sampling yields more diverse, coherent, on‑topic text than greedy/beam or fixed top‑k.  \n   • It also outperforms simple temperature scaling (raising logits to 1/T) because it adapts to changes in the distribution's shape.\n\n5. Takeaways for Practitioners  \n   • Don't default to beam search for open-ended generation—its high likelihood doesn't mean high quality.  \n   • Use nucleus sampling (p between 0.8 and 0.95) for a balance of diversity and coherence.  \n   • Monitor repetition and distinct‑n scores if you need automatic sanity checks.\n\nIn short, "neural text degeneration" is the tendency of likelihood‐maximizing decoders to produce dull or looping text. By recognizing that the shape of the model's probability distribution varies wildly from step to step, nucleus sampling provides an elegant, adaptive way to maintain both coherence and diversity in generated text.",
          "type": "output_text"
        }
      ],
      "role": "assistant",
      "status": "completed",
      "type": "message"
    }
  ],
  "parallel_tool_calls": true,
  "temperature": 1.0,
  "tool_choice": "auto",
  "tools": [],
  "top_p": 1.0,
  "max_output_tokens": null,
  "previous_response_id": null,
  "reasoning": {
    "effort": "medium",
    "generate_summary": null,
    "summary": "detailed"
  },
  "status": "completed",
  "text": {
    "format": {
      "type": "text"
    }
  },
  "truncation": "disabled",
  "usage": {
    "input_tokens": 16,
    "output_tokens": 974,
    "output_tokens_details": {
      "reasoning_tokens": 384
    },
    "total_tokens": 990,
    "input_tokens_details": {
      "cached_tokens": 0
    }
  },
  "user": null,
  "store": true
}



"""
