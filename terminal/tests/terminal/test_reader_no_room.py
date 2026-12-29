"""The picture reader on a card that another program has filled: its out-of-memory lines are read as what they are (strata_control/reader_room.py), also between
the lines of a debugger (a V100 box: "Python Exception <class 'gdb.error'>: Couldn't get registers: No such process")."""
import unittest

from strata_control import reader_room

ALLOC = "ggml_backend_cuda_buffer_type_alloc_buffer: allocating 865.48 MiB on device 0: cudaMalloc failed: out of memory"
BUFFER = "alloc_tensor_range: failed to allocate CUDA0 buffer of size 907524736"
ASSERT = "/data/split-pkg/llama.cpp/ggml/src/ggml-backend.cpp:188: GGML_ASSERT(buffer) failed"


class Find(unittest.TestCase):
    def test_the_three_lines_of_the_v100_launch(self):
        room = reader_room.find([ALLOC, BUFFER, ASSERT])
        self.assertEqual(room.device, 0)
        self.assertAlmostEqual(room.need_mib, 865.48, places=2)

    def test_the_buffer_line_alone_gives_the_size_in_mib(self):
        room = reader_room.find([BUFFER])
        self.assertEqual(room.device, 0)
        self.assertAlmostEqual(room.need_mib, 865.48, places=1)

    def test_amd_buffer_names(self):
        self.assertEqual(reader_room.find(["failed to allocate ROCm2 buffer of size 1048576"]).device, 2)

    def test_the_text_may_come_as_one_string(self):
        self.assertEqual(reader_room.find("\n".join([ALLOC, ASSERT])).device, 0)

    def test_a_plain_out_of_memory_without_numbers_is_still_found(self):
        room = reader_room.find(["CUDA error: cudaMalloc failed: out of memory"])
        self.assertEqual((room.device, room.need_mib), (None, None))

    def test_the_last_failed_allocation_is_the_one_reported(self):
        later = "ggml_backend_cuda_buffer_type_alloc_buffer: allocating 12.00 MiB on device 1: cudaMalloc failed: out of memory"
        room = reader_room.find([ALLOC, later])
        self.assertEqual((room.device, room.need_mib), (1, 12.0))

    def test_lines_that_are_not_about_memory_are_not_found(self):
        for line in ("ggml_cuda_init: failed to initialize CUDA: no CUDA-capable device",       # the harmless one: the reader runs on the processor then
                     "CUDA error: device kernel image is invalid", "strata generate: CUDA error: out of memory",
                     "cudaMalloc failed: CUDA-capable device(s) is/are busy or unavailable", ""):
            with self.subTest(line=line):
                self.assertIsNone(reader_room.find([line]))
        self.assertIsNone(reader_room.find([]))
        self.assertIsNone(reader_room.find(None))

    def test_the_readers_card_number_is_looked_up_in_the_list_it_was_shown(self):
        self.assertEqual(reader_room.physical_card(0, "2,3"), 2)
        self.assertEqual(reader_room.physical_card(1, [2, 3]), 3)
        self.assertEqual(reader_room.physical_card(1, "2,3"), 3)
        self.assertEqual(reader_room.physical_card(0, None), 0)          # it saw every card: its number is the card's
        self.assertEqual(reader_room.physical_card(0, ""), 0)
        self.assertIsNone(reader_room.physical_card(5, "2,3"))
        self.assertIsNone(reader_room.physical_card(0, "GPU-8c3f"))      # a UUID: not a number we can print
        self.assertIsNone(reader_room.physical_card(None, "0"))


class Need(unittest.TestCase):
    def test_the_whole_need_at_a_limit(self):
        self.assertEqual(reader_room.reader_needs_mib(1024), 1536)
        self.assertEqual(reader_room.reader_needs_mib(None), 1536)
        self.assertEqual(reader_room.reader_needs_mib(300), 1536)                 # below the default limit it is not smaller: the warm-up picture is the same
        self.assertAlmostEqual(reader_room.reader_needs_mib(16384), 3674)
        self.assertAlmostEqual(reader_room.reader_needs_mib(0), 3674)             # no limit: the largest the Terminal offers
        self.assertAlmostEqual(reader_room.reader_needs_mib(99999), 3674)
        self.assertTrue(1536 < reader_room.reader_needs_mib(4096) < 3674)

    def test_what_the_person_is_told_is_the_larger_of_the_failed_allocation_and_that(self):
        self.assertEqual(reader_room.whole_need_mib(865.48, 1024), 1536)
        self.assertEqual(reader_room.whole_need_mib(None, 1024), 1536)
        self.assertEqual(reader_room.whole_need_mib(2600, 1024), 2600)
        self.assertAlmostEqual(reader_room.whole_need_mib(865.48, 16384), 3674)

    def test_in_the_sentence(self):
        said, _ = reader_room.could_not_start(0, reader_room.whole_need_mib(865.48), 600)
        self.assertEqual(said, "The picture reader could not start: graphics card 0 has no room for it (it needs about 1.5 GB; 0.6 GB are free).")


class Words(unittest.TestCase):
    """The owner's wording (11-10), exactly."""

    def test_the_summary_line_when_the_processor_reads(self):
        self.assertEqual(reader_room.on_processor(0, 865.48, 114),
                         "Pictures are read on the processor, which is slower: graphics card 0 has no room for the picture reader "
                         "(it needs about 0.8 GB; 0.1 GB are free). To read them on the card, close the other programs that use it and start again.")

    def test_the_error_when_the_launch_ends(self):
        said, nxt = reader_room.could_not_start(0, 865.48, 114)
        self.assertEqual(said, "The picture reader could not start: graphics card 0 has no room for it (it needs about 0.8 GB; 0.1 GB are free).")
        self.assertEqual(nxt, "Close the other programs that use the card and start again, or add --vision off to start without pictures.")

    def test_what_is_not_known_is_left_out(self):
        self.assertEqual(reader_room.could_not_start(2, 865.48, None)[0], "The picture reader could not start: graphics card 2 has no room for it (it needs about 0.8 GB).")
        self.assertEqual(reader_room.could_not_start(2, None, 3000)[0], "The picture reader could not start: graphics card 2 has no room for it (2.9 GB are free).")
        self.assertEqual(reader_room.could_not_start(None, None, None)[0], "The picture reader could not start: the graphics card has no room for it.")
        self.assertEqual(reader_room.could_not_start(None, 865.48, 114)[0],
                         "The picture reader could not start: the graphics card has no room for it (it needs about 0.8 GB; 0.1 GB are free).")
        self.assertIn("the graphics card has no room for the picture reader.", reader_room.on_processor(None))

    def test_the_summary_line_for_any_other_reason(self):
        self.assertEqual(reader_room.not_started_on_processor(0, "/home/u/engine.log"),
                         "Pictures are read on the processor, which is slower: the picture reader could not start on graphics card 0. "
                         "The reason is in the engine's log: /home/u/engine.log.")
        self.assertEqual(reader_room.not_started_on_processor(None, "/home/u/engine.log"),
                         "Pictures are read on the processor, which is slower: the picture reader could not start. The reason is in the engine's log: /home/u/engine.log.")
        self.assertEqual(reader_room.not_started_on_processor(2, None),
                         "Pictures are read on the processor, which is slower: the picture reader could not start on graphics card 2.")
        self.assertEqual(reader_room.not_started_on_processor(), "Pictures are read on the processor, which is slower: the picture reader could not start.")

    def test_a_card_with_next_to_nothing_free_is_not_called_a_tenth(self):
        self.assertIn("(less than 0.1 GB are free)", reader_room.on_processor(0, None, 10))
        self.assertIn("(less than 0.1 GB are free)", reader_room.on_processor(0, None, 0))


if __name__ == "__main__":
    unittest.main()
