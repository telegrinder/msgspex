import threading
import traceback
import warnings

import pytest
from kungfu.library.monad.option import NOTHING
from msgspec import UNSET

from msgspex import Deprecated, Model, Option, decoder, field, field_deprecated

THREADS = 32
ITERATIONS = 20


@pytest.mark.filterwarnings("ignore::PendingDeprecationWarning")
def test_parallel_model_initialization_and_decode() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", PendingDeprecationWarning)

        for _ in range(ITERATIONS):

            class Sample(Model):
                optional_value: Option[int] = field(default=...)
                deprecated_value: Deprecated[int, "`deprecated_value` is deprecated."] = 0
                value: int = 1

                @property
                @field_deprecated("`old_value` is deprecated.")
                def old_value(self) -> int:
                    return self.value

            barrier = threading.Barrier(THREADS)
            errors: list[str] = []

            def worker() -> None:
                try:
                    barrier.wait(timeout=10)
                    model = decoder.convert({"deprecated_value": 42}, type=Sample)
                    assert object.__getattribute__(model, "optional_value") is UNSET
                    assert model.optional_value is NOTHING
                    assert model.deprecated_value == 42
                    assert model.value == 1
                    assert Sample.__model_optional_fields__ == frozenset({"optional_value"})
                    assert Sample.__model_deprecated_fields__ == frozenset({"old_value"})
                    assert "deprecated_value" in Sample.__model_meta_deprecated_fields__

                    constructed_model = Sample(deprecated_value=7)
                    assert constructed_model.optional_value is NOTHING
                    assert constructed_model.deprecated_value == 7
                except BaseException:
                    errors.append(traceback.format_exc())

            threads = [threading.Thread(target=worker) for _ in range(THREADS)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=15)
                assert not thread.is_alive()

            assert not errors, errors[0]
