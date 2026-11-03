"""The optical channel that measures where the cleaning head is.

The channel is one camera on the chassis and two marker groups on the mast. The
section markers report the shape, the constellation reports the head's pose, and
the estimator turns both into one timestamped estimate with a channel state of
its own ([brush pose](../../../../../../docs/hardware/brush-pose.md)).
"""
