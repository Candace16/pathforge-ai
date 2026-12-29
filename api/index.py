import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app.main import app
from app.services import embedding_service

class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        root = Path(__file__).resolve().parent.parent / 'model'
        self.tokenizer = Tokenizer.from_file(str(root / 'tokenizer.json'))
        self.tokenizer.enable_padding()
        self.tokenizer.enable_truncation(max_length=512)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        self.session = ort.InferenceSession(str(root / 'bge.onnx'), opts, providers=['CPUExecutionProvider'])

    def encode(self, texts, **kwargs):
        import numpy as np
        batch = self.tokenizer.encode_batch(texts)
        cols = {'input_ids':'ids','attention_mask':'attention_mask','token_type_ids':'type_ids'}
        feed = {x.name: np.asarray([getattr(t,cols[x.name]) for t in batch],dtype=np.int64) for x in self.session.get_inputs()}
        output = self.session.run(None,feed)[0]
        cls = output[:,0,:] if output.ndim == 3 else output
        return cls / np.maximum(np.linalg.norm(cls,axis=1,keepdims=True),1e-12)

def get_encoder():
    with embedding_service._model_lock:
        if embedding_service._model_instance is None:
            embedding_service._model_instance = Encoder()
        return embedding_service._model_instance

embedding_service.get_embedding_model = get_encoder
